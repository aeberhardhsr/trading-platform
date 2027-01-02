from app.core.db import allrows, dec, digest, doc, job, now, one, require, uid
from app.core.domain import floor
from app.modules.trading.book import market, pause, permit, reserve, snapshot, state

AWAITING_COVER = "Schutzauftrag wird bestätigt"
CONFIRM_SECONDS = 30


def sales_for(s, bot, symbol):
    for o in s["orders"]:
        if o["side"] == "SELL" and o["symbol"] == symbol and bot in o["plan"]["parts"]:
            yield o, dec(o["plan"]["parts"][bot]) * (o["qty"] - o["filled"]) / o["qty"]


def uncovered(s, bot, symbol):
    qty = sum(r["qty"] for r in s["positions"] if r["owner"] == bot and r["asset"] == symbol[:-4])
    for _, remaining in sales_for(s, bot, symbol):
        qty -= remaining
    return qty


def positions_with_coverage(s):
    for row in s["positions"]:
        if row["asset"] == "USDT" or row["qty"] <= 0:
            continue
        bot, symbol, held = row["owner"], row["asset"] + "USDT", row["qty"]
        rest = uncovered(s, bot, symbol)
        yield dict(bot=bot, symbol=symbol, held=held, bound=held - rest, missing=max(0, rest))


def gaps(s):
    return [(p["bot"], p["symbol"]) for p in positions_with_coverage(s) if p["missing"]]


def validate_exit(c, a, s, intent, release, bid, at):
    permit(a, at)
    require(
        confirmed(s)
        and intent["side"] == "SELL"
        and len(intent["parts"]) == 1
        and not intent.get("review")
        and intent.get("type", "LIMIT") == "LIMIT",
        "Schutzdeckung prüfen",
    )
    bot, qty = next(iter(intent["parts"].items()))
    target = doc(c, a, "targets", intent.get("target"))
    require(
        target
        and target["body"]["symbol"] == intent["symbol"]
        and target["body"]["version"] == a["version"]
        and target["body"]["versions"].get(bot) == intent["versions"][bot]
        and target["body"]["until"] == intent["until"]
        and dec(target["body"]["wants"].get(bot, 0)) == -dec(qty),
        "Kein passendes Verkaufsziel",
    )
    b = doc(c, a, "bots", bot)
    require(
        b
        and b["state"] == "RUNNING"
        and doc(c, a, "risk-groups", b["body"]["group"])["state"] == "ACTIVE"
        and b["body"]["profile"] == "RULES"
        and intent["versions"][bot] == b["version"],
        "Bot oder Gruppe pausiert oder geändert",
    )
    orders = [o for o in s["orders"] if bot in o["plan"]["parts"]]
    require(
        {o["id"] for o in orders} == set(release)
        and len(orders) == len(release)
        and all(
            o["side"] == "SELL"
            and o["symbol"] == intent["symbol"]
            and o["state"] == "OPEN"
            and o["reason"] == "NEW"
            and not o["filled"]
            and len(o["plan"]["parts"]) == 1
            and o["plan"]["intent"].get("type") == "STOP_LOSS_LIMIT"
            and o["seal"] == digest(o["plan"])
            and o["qty"] == dec(o["plan"]["parts"][bot])
            and bid > dec(o["plan"]["intent"]["stopPrice"])
            for o in orders
        ),
        "Offener Auftrag oder ausgelöster Schutzstopp",
    )
    require(sum(o["qty"] for o in orders) == dec(qty), "Teilverkauf würde Schutzdeckung aufheben")


def confirmed(s):
    # Reservations prevent double selling, but do not prove exchange coverage.
    return not gaps(s) and not any(
        o["state"] in ("UNKNOWN", "SENDING", "CANCEL_PENDING")
        or (
            o["side"] == "SELL"
            and (
                o["state"] not in ("OPEN", "PARTIAL")
                or o["reason"] not in ("NEW", "PARTIALLY_FILLED", "PARTIAL")
            )
        )
        for o in s["orders"]
    )


def awaiting_cover(a):
    return a["state"] == "RECOVERING" and a["reason"] == AWAITING_COVER and not a["hard"]


def check_cover_timeout(c, a):
    if awaiting_cover(a) and (now() - a["since"]).total_seconds() >= CONFIRM_SECONDS:
        pause(c, a, "Schutzdeckung nicht rechtzeitig bestätigt", True)


def monitor(c, a, changed_order=None):
    s = snapshot(c, a)
    missing = [p for p in positions_with_coverage(s) if p["missing"]]
    expected = True
    for position in missing:
        bot, symbol = position["bot"], position["symbol"]
        pending = one(
            c,
            """select 1 from jobs where task='protect' and aid=:a
          and body->>'bot'=:bot and body->>'symbol'=:symbol and status in ('WORKING','PENDING')""",
            a=a["id"],
            bot=bot,
            symbol=symbol,
        )
        related = (
            changed_order and changed_order["symbol"] == symbol and bot in changed_order["plan"]["parts"]
        )
        if related:
            if changed_order["side"] != "BUY" and not changed_order["plan"].get("release"):
                expected = False
        elif not (pending and awaiting_cover(a)):
            expected = False
        if not pending:
            # Keep the observed gap even if the worker covers it before the page opens.
            if related:
                position.update(order=changed_order["id"], side=changed_order["side"])
            job(c, a, "protect", position)
    check_cover_timeout(c, a)
    if awaiting_cover(a):
        from app.modules.operations.release import checks

        if not expected:
            pause(c, a, "Schutzdeckung fehlt", True)
        elif a["enabled"] and confirmed(s) and not checks(a, now()):
            state(c, a, "READY", "Schutzdeckung bestätigt")
    elif missing and expected and a["enabled"] and a["state"] == "READY" and not a["hard"]:
        state(c, a, "RECOVERING", AWAITING_COVER)
    elif missing and not a["hard"]:
        pause(c, a, "Schutzdeckung fehlt", True)


def protection_report(c, a, s):
    positions = list(positions_with_coverage(s))
    for p in positions:
        p["sales"] = list(sales_for(s, p["bot"], p["symbol"]))
    # A completed job may have been rejected by risk. Its trace links both old and new jobs
    # to the decision and, where applicable, the current state of the resulting order.
    history = allrows(
        c,
        """with recent as (
               select * from jobs where aid=:a and task='protect' order by created desc,id desc limit 10
           )
           select j.created,j.body,j.status,j.attempts,j.result,e.body->>'reason' as rejection,
                  o.id as oid,o.state,o.reason,o.qty
           from recent j
           left join events e on e.aid=j.aid and e.trace=j.id and e.kind='risk.decision.recorded'
           left join orders o on o.aid=j.aid and o.id=e.ref
           order by j.created desc,j.id desc""",
        a=a["id"],
    )
    return dict(positions=positions, missing=any(p["missing"] for p in positions), history=history)


def protect(c, a, data):
    symbol = data["symbol"]
    i = data["bot"]
    b = doc(c, a, "bots", i)
    d = market(c, symbol, a["policy"], now())
    require(
        "STOP_LOSS_LIMIT" in d["types"] and a["policy"]["protection"] == "STOP_LOSS_LIMIT", "Schutztyp fehlt"
    )
    qty = uncovered(snapshot(c, a), i, symbol)
    if qty <= 0:
        return
    trigger = floor(dec(d["bid"]) * (1 - dec(b["body"]["stop"])), dec(d["tick"]))
    price = floor(trigger * (1 - dec(a["policy"]["deviation"])), dec(d["tick"]), True)
    require(0 < price <= trigger < dec(d["bid"]), "Schutzpreis ungültig")
    intent = dict(
        aid=a["id"],
        mode=a["mode"],
        symbol=symbol,
        side="SELL",
        parts={i: qty},
        price=price,
        type="STOP_LOSS_LIMIT",
        stopPrice=str(trigger),
        versions={i: b["version"]},
        version=a["version"],
        origin=uid(),
        until=now().timestamp() + 30,
    )
    order = reserve(c, intent)
    if not order:
        pause(c, a, "Schutzauftrag abgelehnt", True)
    return order
