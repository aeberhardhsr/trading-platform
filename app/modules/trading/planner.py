import os
from datetime import datetime, timedelta
from decimal import Decimal as D

from app.core.db import Problem, account, allrows, dec, digest, doc, event, job, now, one, put, require
from app.core.domain import Bot, regime, target
from app.core.intervals import close_time
from app.integrations.market import complete, history
from app.modules.trading.book import book, market, order_plan, pending, permit, reserve, snapshot
from app.modules.trading.evaluator import bounded


def cycle(c, data):
    a = account(c)
    require(a["enabled"], "Umgebung inaktiv", 409)
    stamp = datetime.fromisoformat(data["stamp"])
    symbol = data["symbol"]
    frame = data["frame"]
    rows = history(c, symbol, frame, stamp)
    require(complete(rows, frame), "Kerzenlücke")
    closed = close_time(stamp, frame)
    instant = now()
    require(instant < closed + timedelta(seconds=60), "Kerze zu alt")
    # A delayed decision must not survive the next candle, especially for 1s.
    deadline = min(instant + timedelta(seconds=30), close_time(closed, frame))
    if deadline <= instant:
        return
    bars = [r["body"] for r in rows]
    s = snapshot(c, a)
    key = digest([a["id"], symbol, frame, stamp])
    if doc(c, a, "targets", key):
        return
    current = {x["owner"]: x["qty"] for x in s["positions"] if x["asset"] == symbol[:-4]}
    for o in s["orders"]:
        if o["symbol"] == symbol and o["plan"]["intent"].get("type") != "STOP_LOSS_LIMIT":
            for i, q in o["plan"]["parts"].items():
                current[i] = current.get(i, 0) + dec(q) * (o["qty"] - o["filled"]) / o["qty"] * (
                    1 if o["side"] == "BUY" else -1
                )
    previous = doc(c, a, "phase", symbol + frame)
    phase = regime(bars, previous["body"]["phase"] if previous else "NORMAL", 3, D(".05"), D(".02"))
    wants = {}
    versions = {}
    for row in allrows(
        c,
        """select * from docs where aid=:a and kind='bots' and state in ('WARMING_UP','RUNNING')
    and body->>'symbol'=:s and body->>'frame'=:f and body->>'profile'='RULES' order by id""",
        a=a["id"],
        s=symbol,
        f=frame,
    ):
        bot = Bot(**row["body"])
        i = row["id"]
        held = current.get(i, D(0))
        try:
            runner = bounded if os.environ.get("DB_ROLE") == "portfolio" else target
            prior = doc(c, a, "phase", "age-" + i)
            age = prior["body"]["age"] + 1 if prior else 0
            goal, code = runner(bot, bars, held, age)
            if code != "WARMING_UP":
                put(
                    c,
                    a,
                    "phase",
                    "age-" + i,
                    dict(age=age, last=stamp),
                    "ACTIVE",
                    (prior or {}).get("version"),
                )
            if code == "WARMING_UP":
                continue
            if row["state"] == "WARMING_UP":
                row = put(c, a, "bots", i, row["body"], "RUNNING", row["version"])
            signal = dict(
                bot=i,
                origin=key,
                rule=bot.revision,
                goal=goal,
                reason=code,
                input=data,
                held=held,
                valid_until=deadline,
            )
            event(c, a, "signal.created", signal, digest([key, i, bot.revision]))
            versions[i] = row["version"]
            if goal != held:
                wants[i] = goal - held
        except (Problem, ArithmeticError) as e:
            put(c, a, "bots", i, row["body"], "ERROR", row["version"])
            event(c, a, "bot.error", dict(error=str(e)), i)
    put(
        c,
        a,
        "phase",
        symbol + frame,
        dict(
            phase=phase,
            stamp=stamp,
            rule="phase-v1",
            changed=now()
            if not previous or previous["body"]["phase"] != phase
            else previous["body"]["changed"],
        ),
        "ACTIVE",
        (previous or {}).get("version"),
    )
    result = dict(
        symbol=symbol,
        versions=versions,
        wants=wants,
        phase=phase,
        version=a["version"],
        until=deadline.timestamp(),
        origin=key,
    )
    put(c, a, "targets", key, result)
    if wants:
        job(c, a, "risk", result, "risk" + key)


def net(c, data):
    a = account(c)
    require(a["enabled"] and a["version"] == data["version"], "Umgebung oder Version geändert", 409)
    symbol = data["symbol"]
    d = market(c, symbol, a["policy"], now())
    wants = {i: dec(q) for i, q in data["wants"].items()}

    def intent(side, parts):
        return dict(
            aid=a["id"],
            mode=a["mode"],
            review=data.get("review"),
            symbol=symbol,
            parts=parts,
            side=side,
            price=data.get("limit", d["ask" if side == "BUY" else "bid"]),
            origin=data["origin"] + side,
            until=data["until"],
            versions=data["versions"],
            version=data["version"],
        )

    transferred = False
    for seller in sorted(wants):
        if wants[seller] >= 0:
            continue
        for buyer in sorted(wants):
            if wants[buyer] <= 0:
                continue
            q = min(wants[buyer], -wants[seller])
            if not q:
                continue
            ref = digest([data["origin"], seller, buyer])
            if one(c, "select 1 from ledger where aid=:a and ref=:r", a=a["id"], r=ref):
                continue
            try:
                permit(a, now())
                sell = order_plan(c, a, intent("SELL", {seller: q}), now())
                # Internal transfers release the same exposure and do not debit cash.
                b = doc(c, a, "bots", buyer)
                bot = Bot(**b["body"])
                g = doc(c, a, "risk-groups", bot.group)
                require(
                    b["state"] == "RUNNING"
                    and g["state"] == "ACTIVE"
                    and data["versions"][buyer] == b["version"]
                    and bot.symbol == symbol,
                    "Ziel gesperrt",
                )
                require(
                    doc(c, a, "bots", seller)["body"]["group"] == bot.group, "Gruppenwechsel separat prüfen"
                )
                s = snapshot(c, a)
                bound = sum(
                    o["reserved"] for o in s["orders"] if o["side"] == "BUY" and buyer in o["plan"]["parts"]
                )
                price = dec(d["bid"])
                q = min(q, sell["qty"], (bot.budget - s["values"].get(buyer, 0) - bound) / price)
                if q <= 0:
                    continue
                book(c, a, ref, symbol[:-4], q, "internal", buyer, seller)
                event(c, a, "transfer", dict(seller=seller, buyer=buyer, price=price, qty=q), ref)
                transferred = True
                wants[seller] += q
                wants[buyer] -= q
            except Problem as e:
                event(c, a, "transfer.rejected", dict(reason=str(e)), ref)
    if transferred:
        from app.modules.trading.protection import monitor

        monitor(c, a)
    for side, sign in [("SELL", -1), ("BUY", 1)]:
        parts = {i: q * sign for i, q in wants.items() if q * sign > 0}
        if parts and side == "SELL" and not data.get("review") and "limit" not in data:
            stops = [
                o
                for o in pending(c, a)
                if o["symbol"] == symbol and o["plan"]["intent"].get("type") == "STOP_LOSS_LIMIT"
            ]
            for i in sorted(parts):
                ids = [o["id"] for o in stops if i in o["plan"]["parts"]]
                if ids:
                    exit_intent = intent(side, {i: parts.pop(i)})
                    exit_intent["target"] = data["origin"]
                    exit_intent["origin"] += "-" + i
                    reserve(c, exit_intent, release=ids)
        if parts:
            reserve(c, intent(side, parts))
