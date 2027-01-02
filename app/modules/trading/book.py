from decimal import Decimal as D

from app.core.db import (
    Problem,
    account,
    allrows,
    dec,
    digest,
    doc,
    docs,
    enc,
    event,
    job,
    now,
    one,
    put,
    require,
    sql,
    uid,
)
from app.core.domain import Bot, Group, allocate, capacity, floor, group_limit, size

# Staged exits have no reservation. Their stops still own the quantity.
ACTIVE = "state not in ('FINAL','VOID','WAITING_STOP','RELEASING')"


def alert(c, a, msg, key="risk", level="CRITICAL"):
    old = doc(c, a, "alerts", key)
    if old and old["body"]["message"] == msg and old["state"] != "RESOLVED":
        return
    put(c, a, "alerts", key, dict(message=msg, level=level), "OPEN", (old or {}).get("version"))
    job(c, a, "notify", dict(key=key, level=level))


def state(c, a, status, reason, hard=False):
    since = sql(
        c,
        "update accounts set state=:s,reason=:r,since=clock_timestamp(),hard=:h where id=:i returning since",
        s=status,
        r=reason,
        h=hard,
        i=a["id"],
    ).scalar_one()
    event(c, a, "account.state", dict(before=a["state"], after=status, reason=reason, hard=hard))
    a.update(state=status, hard=hard, reason=reason, since=since)


def invalidate(c, a, reason, bot=None):
    for o in pending(c, a):
        if o["side"] == "BUY" and o["state"] == "RESERVED" and (not bot or bot in o["plan"]["parts"]):
            void(c, a, o, reason)


def pause(c, a, reason, hard=False):
    invalidate(c, a, reason)
    for o in allrows(c, "select id from orders where aid=:a and state='WAITING_STOP'", a=a["id"]):
        void(c, a, o, reason)
    if not a["hard"]:
        state(c, a, "BLOCKED" if hard else "PAUSED", reason, hard)
    if hard:
        alert(c, a, reason)


def pending(c, a):
    return allrows(c, "select * from orders where aid=:a and " + ACTIVE + " order by created", a=a["id"])


def void(c, a, o, reason):
    sql(
        c,
        """update orders set state='VOID',reason=:r,reserved=0,closed=now()
           where id=:i and state in ('RESERVED','WAITING_STOP','RELEASING')""",
        r=reason,
        i=o["id"],
    )
    event(c, a, "order.void", dict(reason=reason), o["id"])


def book(c, a, ref, asset, amount, kind, owner="cash", other="exchange"):
    require(amount.is_finite() and owner != other, "Buchungsfehler")
    res = sql(
        c,
        """insert into ledger(aid,ref,asset,amount,kind,owner,counterparty,trace)
 values(:a,:r,:s,:q,:k,:b,:o,:t) on conflict do nothing""",
        a=a["id"],
        r=ref,
        s=asset,
        q=amount,
        k=kind,
        b=owner,
        o=other,
        t=c.info.get("trace", ref),
    )
    if res.rowcount:
        event(c, a, "ledger." + kind, dict(asset=asset, amount=amount, owner=owner, other=other), ref)
        return True
    return False


def positions(c, a):
    return allrows(c, "select asset,owner,qty from account_balances where aid=:a and qty<>0", a=a["id"])


def snapshot(c, a, policy=None):
    p = policy if policy is not None else a["policy"]
    prices = {r["symbol"][:-4]: dec(r["body"]["bid"]) for r in allrows(c, "select * from quotes_current")}
    held = positions(c, a)
    values: dict[str, D] = {}
    cash = D(0)
    incomplete = []
    for row in held:
        s = row["asset"]
        if s == "USDT":
            cash += row["qty"]
        elif s not in prices:
            incomplete.append(s)
        else:
            values[row["owner"]] = values.get(row["owner"], D(0)) + row["qty"] * prices[s]
    orders = pending(c, a)
    o = sum((r["reserved"] for r in orders if r["side"] == "BUY"), D(0))
    x = sum(values.values(), D(0))
    e = cash + x
    r = max(dec(p.get("reserve", 0)), dec(p.get("percent", 0)) * e)
    locked = min(o, dec(p.get("locked", 0)))
    b, free = capacity(e, dec(p.get("cap", 0)), r, x, o, cash - locked, o - locked, dec(p.get("buffer", 0)))
    flows = sql(
        c, "select coalesce(sum(flows),0) from account_balances where aid=:a and asset='USDT'", a=a["id"]
    ).scalar()
    return dict(
        equity=e if not incomplete else None,
        cash=cash,
        invested=x,
        reserved=o,
        available=free if not incomplete else 0,
        budget=b,
        reserve=r,
        net=e - flows if not incomplete else None,
        flows=flows,
        missing=incomplete,
        positions=held,
        values=values,
        orders=orders,
    )


def group_metrics(c, a, s, previous, day):
    result = {}
    groups = {r["id"]: Group(**r["body"]) for r in docs(c, a, "risk-groups")}
    bots = {
        r["id"]: r["body"]
        for r in allrows(c, "select id,body from docs where kind='bots' and aid=:a", a=a["id"])
    }
    cash = {row["owner"]: row["qty"] for row in s["positions"] if row["asset"] == "USDT"}
    bound: dict[str, D] = {}
    for order in s["orders"]:
        if order["side"] == "BUY":
            for owner, quantity in order["plan"]["parts"].items():
                bound[owner] = bound.get(owner, D(0)) + order["reserved"] * dec(quantity) / order["qty"]
    turnover = {
        row["owner"]: row["total"]
        for row in allrows(
            c,
            "select owner,sum(abs(amount)) total from ledger where aid=:a and kind='trade' and created>=date_trunc('day',now()) group by owner",
            a=a["id"],
        )
    }
    violation = None
    for name, rule in groups.items():
        members = [i for i, b in bots.items() if b["group"] == name]
        net = sum((s["values"].get(i, 0) + cash.get(i, 0) for i in members), D(0))
        old = previous.get(name, {})
        base = dec(old.get("base", 0)) if old.get("day", day) == day else dec(old["net"])
        peak = max(net, dec(old.get("peak", 0)))
        capital = dec(old.get("capital", 0)) or group_limit(s["budget"], rule)
        loss = max(D(0), base - net)
        dd = (peak - net) / (capital + peak) if capital + peak > 0 else None
        exposure = {i: s["values"].get(i, 0) + bound.get(i, 0) for i in members}
        position_count = sum(v > 0 for v in exposure.values())
        traded = sum((turnover.get(i, 0) for i in members), D(0))
        costs = dec(a["policy"]["fee"]) + dec(a["policy"]["deviation"])
        risk = sum((max(D(0), v) * (dec(bots[i]["stop"]) + costs) for i, v in exposure.items()), D(0))
        result[name] = dict(
            net=net,
            day=day,
            base=base,
            peak=peak,
            capital=capital,
            loss=loss,
            drawdown=dd,
            turnover=traded,
            positions=position_count,
            risk=risk,
        )
        if (
            loss >= rule.loss
            or (dd is not None and dd >= rule.drawdown)
            or risk > rule.risk
            or traded > rule.turnover
            or position_count > rule.positions
        ):
            violation = "Gruppenlimit erreicht – " + rule.name
    return result, violation


def limits(c, a, s):
    if s["missing"]:
        return
    latest = doc(c, a, "performance", "last")
    prev = latest["body"] if latest else {}
    p = a["policy"]
    day = str(now().date())
    base = dec(prev.get("base", 0)) if prev.get("day", day) == day else dec(prev["net"])
    index = D(100)
    if dec(prev.get("equity", 0)) > 0:
        index = dec(prev["index"]) * (s["equity"] - s["flows"] + dec(prev["flows"])) / dec(prev["equity"])
    peak = max(index, dec(prev.get("peak", 100)))
    drawdown = 1 - index / peak
    loss = max(0, base - s["net"])
    groups, violation = group_metrics(c, a, s, prev.get("groups", {}), day)
    data = dict(
        groups=groups,
        maximum=max(dec(prev.get("maximum", 0)), drawdown),
        day=day,
        base=base,
        index=index,
        peak=peak,
        loss=loss,
        drawdown=drawdown,
        **{k: s[k] for k in ("equity", "net", "flows")},
    )
    if enc(data) != enc(prev):
        put(c, a, "performance", "last", data, "ACTIVE", (latest or {}).get("version"))
    if not a["hard"] and (
        (dec(p.get("loss", 0)) > 0 and loss >= dec(p["loss"]))
        or (dec(p.get("drawdown", 0)) > 0 and drawdown >= dec(p["drawdown"]))
    ):
        pause(c, a, "Verlustgrenze erreicht", True)
    elif violation and not a["hard"]:
        pause(c, a, violation, True)
    return data


def market(c, symbol, p, at):
    m = one(c, "select * from quotes_current where symbol=:s", s=symbol)
    require(m and not m["gap"], "Marktdaten fehlen oder Lücke")
    d = m["body"]
    for key, stamp in [("max_age", m["seen"]), ("filter_age", m["filters_at"])]:
        age = (at - stamp).total_seconds()
        require(-2 <= age <= float(p[key]), f"{key} überschritten ({age:.1f} s)")
    require(d["status"] == "TRADING" and "LIMIT" in d["types"], "Handel ausgesetzt")
    bid, ask = dec(d["bid"]), dec(d["ask"])
    require(0 < bid <= ask and (ask - bid) / bid <= dec(p["spread"]), "Spread oder Preis ungültig")
    require(abs(dec(d.get("drift", 0))) <= dec(p["drift"]), "Zeitabweichung")
    return d


def permit(a, at):
    require(a["enabled"] and a["state"] == "READY" and not a["hard"], a["reason"], 409)
    from app.modules.operations.release import checks

    errors = checks(a, at)
    require(not errors, ", ".join(errors), 409)


def order_plan(c, a, intent, at, ignore=None, *, release=()):
    if intent.get("review"):
        from app.modules.research.review import recheck

        recheck(c, a, intent)
    side = intent["side"]
    buy = side == "BUY"
    require(
        side in ("BUY", "SELL")
        and intent["aid"] == a["id"]
        and intent["mode"] == a["mode"]
        and a["version"] == intent["version"],
        "Konto oder Regelversion geändert",
    )
    require(at.timestamp() < intent["until"], "Signal abgelaufen")
    symbol = intent["symbol"]
    p = a["policy"]
    d = market(c, symbol, p, at)
    step = dec(d["step"])
    ref = dec(d["ask" if buy else "bid"])
    price = floor(dec(intent["price"]), dec(d["tick"]), not buy)
    kind = intent.get("type", "LIMIT")
    require(a["enabled"] or kind == "STOP_LOSS_LIMIT", "Inaktive Umgebung")
    if kind == "STOP_LOSS_LIMIT":
        trigger = dec(intent["stopPrice"])
        require(
            not buy
            and kind in d["types"]
            and p.get("protection") == kind
            and 0 < price <= trigger < ref
            and price >= trigger * (1 - dec(p["deviation"])),
            "Schutzgrenze verletzt",
        )
    elif kind == "LIMIT":
        require(price > 0 and abs(price / ref - 1) <= dec(p["deviation"]), "Preisgrenze verletzt")
    else:
        raise Problem("Ordertyp nicht freigegeben")
    s = snapshot(c, a)
    if buy:
        limits(c, a, s)
        permit(a, at)
        from app.modules.trading.protection import confirmed

        require(confirmed(s), "Schutzdeckung oder Auftragsstatus unbestätigt")
        require(not s["missing"], "Bewertung fehlt")
    if release:
        from app.modules.trading.protection import validate_exit

        validate_exit(c, a, s, intent, release, ref, at)
    others = [o for o in s["orders"] if o["id"] != ignore and o["id"] not in release]
    fee = dec(p["fee"])
    unit = price * (1 + fee)
    bots = {x["id"]: x for x in docs(c, a, "bots")}
    groups = {x["id"]: x for x in docs(c, a, "risk-groups")}
    bound: dict[str, D] = {}
    for o in others:
        if o["side"] == side:
            for i, q in o["plan"]["parts"].items():
                bound[i] = bound.get(i, 0) + dec(q) * (o["qty"] - o["filled"]) / o["qty"] * (
                    o["reserved"] / (o["qty"] - o["filled"]) if buy and o["qty"] > o["filled"] else 1
                )
    used = {i: s["values"].get(i, 0) + bound.get(i, 0) for i in bots}
    held = {r["owner"]: r["qty"] for r in s["positions"] if r["asset"] == symbol[:-4]}
    total = dec(d["liquidity"])
    if buy:
        same = sum(v for i, v in used.items() if bots[i]["body"]["symbol"] == symbol)
        cluster = p.get("clusters", {}).get(symbol, [symbol])
        related = sum(v for i, v in used.items() if bots[i]["body"]["symbol"] in cluster)
        released = sum(o["reserved"] for o in s["orders"] if o["id"] == ignore)
        total = min(
            total,
            (s["available"] + released) / unit,
            (dec(p["asset"]) - same) / unit,
            (dec(p["cluster"]) - related) / unit,
        )
    terms = set()
    requests: dict[str, list] = {}
    for i, amount in intent["parts"].items():
        require(i in bots and bots[i]["body"]["symbol"] == symbol, "Botzuordnung ungültig")
        row = bots[i]
        bot = Bot(**row["body"])
        terms.add("GTC" if kind == "STOP_LOSS_LIMIT" else bot.time_in_force)
        require(intent["versions"][i] == row["version"] or not buy, "Botversion geändert")
        q = dec(amount)
        require(q > 0, "Menge ungültig")
        if buy:
            require(
                (row["state"] == "RUNNING" or (intent.get("review") and row["state"] == "WARMING_UP"))
                and groups[bot.group]["state"] == "ACTIVE",
                "Bot oder Gruppe pausiert",
            )
            require(bot.profile != "REVIEW" or intent.get("review"), "Bestätigung fehlt")
            g = Group(**groups[bot.group]["body"])
            require(symbol in g.symbols and bot.strategy in g.strategies, "Gruppenfreigabe fehlt")
            q = min(
                q,
                (bot.budget - used[i]) / unit,
                size(g.risk, price * bot.stop, price * (fee + dec(p["deviation"]))) - used[i] / price,
            )
        else:
            q = min(q, held.get(i, 0) - bound.get(i, 0))
        requests.setdefault(bot.group, []).append((i, bot.priority, max(D(0), q)))
    require(len(terms) == 1, "Unvereinbare Gültigkeiten")
    validity = terms.pop()
    if release and validity == "GTC":
        # An unfilled exit must return to protection instead of resting indefinitely.
        validity = "IOC"
    require(intent.get("timeInForce", validity) == validity, "Nicht zugelassene Gültigkeit")
    combined: list[tuple] = []
    for group, rows in requests.items():
        if buy:
            g = Group(**groups[group]["body"])
            members = [i for i in bots if bots[i]["body"]["group"] == group]
            phases = [doc(c, a, "phase", symbol + bots[i]["body"]["frame"]) for i, _, _ in rows]
            factor = D(1)
            for phase in phases:
                if phase and g.phase_factors:
                    from datetime import datetime

                    code = phase["body"]["phase"]
                    if (
                        code == "NORMAL"
                        and phase["version"] > 1
                        and (at - datetime.fromisoformat(phase["body"]["changed"])).total_seconds()
                        < g.cooldown
                    ):
                        factor = D(0)
                    factor = min(factor, g.phase_factors.get(code, D(0)))
            room = group_limit(s["budget"], g) * factor - sum(used[i] for i in members)
            asset = g.asset - sum(used[i] for i in members if bots[i]["body"]["symbol"] == symbol)
            turnover = sql(
                c,
                "select coalesce(sum(abs(amount)),0) from ledger where aid=:a and owner=any(:m) and kind='trade' and created>=date_trunc('day',now())",
                a=a["id"],
                m=members,
            ).scalar()
            open_risk = sum(
                used[i] * (dec(bots[i]["body"]["stop"]) + fee + dec(p["deviation"])) for i in members
            )
            risk_per_unit = max(dec(bots[i]["body"]["stop"]) for i, _, _ in rows) + fee + dec(p["deviation"])
            room = min(room, (g.risk - open_risk) / risk_per_unit)
            room = min(room, asset, g.turnover - turnover - sum(bound.get(i, 0) for i in members))
            used_slots = {i for i in members if used[i] > 0}
            new_slots = sorted(
                (r for r in rows if r[0] not in used_slots and r[2] > 0), key=lambda r: (r[1], r[0])
            )
            accepted = used_slots | {r[0] for r in new_slots[: max(0, g.positions - len(used_slots))]}
            rows = [r for r in rows if r[0] in accepted]
            group_parts = allocate(rows, max(D(0), room / unit), step)
            combined.extend((i, priority, group_parts[i]) for i, priority, q in rows)
        else:
            combined.extend(rows)
    parts = {i: q for i, q in allocate(combined, max(D(0), min(total, dec(d["maxQty"]))), step).items() if q}
    qty = sum(parts.values(), D(0))
    require(
        qty > 0 and qty >= dec(d["minQty"]) and qty * price >= dec(d["minimum"]),
        f"Mindestwert unterschritten · {qty * price:f} von {d['minimum']} USDT"
        if qty * price < dec(d["minimum"]) and qty > 0
        else "Budget oder Mindestwert unterschritten"
        if buy
        else "Bestand gebunden oder Mindestwert unterschritten",
    )
    require(qty * price <= dec(d.get("maximum", "1e18")), "Maximalwert überschritten")
    return dict(
        qty=qty,
        parts=parts,
        price=price,
        reference=ref,
        reserved=qty * unit if buy else qty,
        fee=fee,
        filters=d["revision"],
        time_in_force=validity,
        available=s["available"],
    )


def decision_context(c, a, intent):
    rule = a["policy"]
    quote = one(c, "select body,seen,gap,filters_at from quotes_current where symbol=:s", s=intent["symbol"])
    values = snapshot(c, a)
    return dict(
        version=a["version"],
        limits={
            k: rule.get(k)
            for k in (
                "cap",
                "reserve",
                "asset",
                "cluster",
                "max_age",
                "filter_age",
                "spread",
                "drift",
                "loss",
                "drawdown",
                "deviation",
            )
        },
        measured={k: values[k] for k in ("available", "reserved", "equity", "missing", "invested")},
        quote=quote,
        sync=a["sync"],
        state=a["state"],
    )


def reserve(c, intent, clock=now, *, release=()):
    a = account(c)
    origin = intent["origin"]
    old = one(c, "select * from orders where aid=:a and origin=:r", a=a["id"], r=origin)
    if old:
        return old
    try:
        plan = order_plan(c, a, intent, clock(), release=release)
        if release:
            require(
                not one(
                    c,
                    """select 1 from orders where aid=:a and state in ('WAITING_STOP','RELEASING')
                         and plan->'parts' ? :bot""",
                    a=a["id"],
                    bot=next(iter(intent["parts"])),
                ),
                "Schutzstorno bereits geplant",
            )
            require(
                plan["parts"] == {i: dec(q) for i, q in intent["parts"].items()}, "Ausstiegsmenge geändert"
            )
            plan.update(release=release, sender=a["sender"])
    except Problem as e:
        event(
            c,
            a,
            "risk.decision.recorded",
            dict(decision="REJECT", reason=str(e), intent=intent, **decision_context(c, a, intent)),
            origin,
        )
        return None
    oid = uid()
    decision = "REDUCE" if plan["qty"] < sum(map(dec, intent["parts"].values())) else "APPROVE"
    plan.update(intent=intent, decision=decision)
    event(c, a, "risk.decision.recorded", dict(plan, **decision_context(c, a, intent)), oid)
    return one(
        c,
        """insert into orders(id,aid,origin,side,symbol,qty,price,reserved,state,plan,seal,version,expires)
 values(:i,:a,:r,:side,:s,:q,:p,:v,:state,:plan,:seal,:ver,to_timestamp(:until)) returning *""",
        i=oid,
        a=a["id"],
        r=origin,
        side=intent["side"],
        s=intent["symbol"],
        q=plan["qty"],
        p=plan["price"],
        state="WAITING_STOP" if release else "RESERVED",
        v=0 if release else plan["reserved"],
        plan=enc(plan),
        seal=digest(plan),
        ver=a["version"],
        until=intent["until"],
    )


def verify_plan(c, a, o, at, *, staging=False):
    plan = o["plan"]
    intent = plan["intent"]
    require(
        digest(plan) == o["seal"] and o["side"] == intent["side"] and o["symbol"] == intent["symbol"],
        "Parameter verändert",
    )
    release = plan.get("release", ())
    if staging:
        require(release and not o["reserved"] and plan["sender"] == a["sender"], "Ausstieg veraltet")
    if release and not staging:
        permit(a, at)
        require(
            plan["sender"] == a["sender"]
            and all(
                one(
                    c,
                    """select 1 from orders where aid=:a and id=:i and state='FINAL'
                 and reason='CANCELED' and filled=0""",
                    a=a["id"],
                    i=i,
                )
                for i in release
            ),
            "Schutzstorno nicht bestätigt",
        )
    check = order_plan(c, a, intent, at, o["id"], release=release if staging else ())
    if release and check["time_in_force"] == "GTC":
        check["time_in_force"] = "IOC"
    require(
        all(
            enc(check[k]) == enc(plan[k])
            for k in ("parts", "price", "filters", "qty", "reserved", "time_in_force")
        )
        and all(o[k] == check[k] for k in ("price", "qty"))
        and (staging or o["reserved"] == check["reserved"]),
        "Filter, Risiko oder Menge geändert",
    )


def prepare(c, oid, epoch, clock=now):
    a = account(c)
    require(epoch == a["sender"], "Sender abgelöst", 409)
    o = one(
        c, "select * from orders where aid=:a and id=:i and state='RESERVED' for update", a=a["id"], i=oid
    )
    if not o:
        return
    try:
        verify_plan(c, a, o, clock())
    except Problem as e:
        void(c, a, o, str(e))
        if o["side"] == "SELL":
            from app.modules.trading.protection import monitor

            monitor(c, a)
        return
    sql(c, "update orders set state='SENDING',sent=clock_timestamp() where id=:i", i=oid)
    event(c, a, "order.attempt", dict(epoch=epoch, plan=o["plan"]), oid)
    return o


def distribute(value, parts):
    total = sum(map(dec, parts.values()))
    left = value
    for index, i in enumerate(sorted(parts)):
        share = left if index == len(parts) - 1 else floor(value * dec(parts[i]) / total, D("1e-18"))
        yield i, share
        left -= share


def update_order(c, oid, status, trades, cumulative, exchange_time=None, *, replacing=False):
    a = account(c)
    o = one(c, "select * from orders where aid=:a and id=:i for update", a=a["id"], i=oid)
    require(o, "Fremde Order")
    symbol = o["symbol"]
    sign = 1 if o["side"] == "BUY" else -1
    done = o["filled"]
    c.info["trace"] = oid
    for t in trades:
        q, price, fee = map(dec, (t["qty"], t["price"], t["fee"]))
        require(q > 0 and price > 0 and fee >= 0, "Ungültige Ausführung")
        asset = t["asset"]
        ref = symbol + "-" + str(t["id"])
        rate = 1 if asset == "USDT" else price if asset == symbol[:-4] else t.get("rate")
        added = sql(
            c,
            """insert into fills(aid,symbol,trade,oid,qty,price,fee,asset,rate) values(:a,:s,:t,:o,:q,:p,:f,:u,:r) on conflict do nothing""",
            a=a["id"],
            s=symbol,
            t=str(t["id"]),
            o=oid,
            q=q,
            p=price,
            f=fee,
            u=asset,
            r=rate,
        )
        if not added.rowcount:
            continue
        done += q
        require(done <= o["qty"], "Überfüllung")
        parts = o["plan"]["parts"]
        for i, v in distribute(q, parts):
            book(c, a, ref, symbol[:-4], v * sign, "fill", i)
        for i, v in distribute(q * price, parts):
            book(c, a, ref, "USDT", -v * sign, "trade", i)
        if fee:
            for i, v in distribute(fee, parts):
                book(c, a, ref, asset, -v, "fee", i)
        event(
            c,
            a,
            "fill.booked",
            dict(trade=t, rate=rate, slippage=sign * (price - dec(o["plan"]["reference"]))),
            oid,
        )
    final = status in ("FILLED", "CANCELED", "EXPIRED", "REJECTED", "EXPIRED_IN_MATCH")
    if o["state"] == "FINAL":
        if done != o["filled"]:
            sql(c, "update orders set filled=:q where id=:oid", q=done, oid=oid)
            pause(c, a, "Verspätete Ausführung nach Abschluss", True)
        return
    unknown = dec(cumulative) > done or status == "UNKNOWN" or (status == "FILLED" and done != o["qty"])
    new = (
        "UNKNOWN"
        if unknown
        else "FINAL"
        if final or done == o["qty"]
        else "CANCEL_PENDING"
        if o["state"] == "CANCEL_PENDING"
        else "PARTIAL"
        if done
        else "OPEN"
    )
    rest = (o["qty"] - done) * dec(o["plan"]["reserved"]) / o["qty"] if new != "FINAL" else D(0)
    sql(
        c,
        """update orders set state=:s,reason=:r,filled=:f,reserved=:b,answered=coalesce(answered,now()),closed=case when :s='FINAL' then now() end where id=:i""",
        s=new,
        r=status,
        f=done,
        b=rest,
        i=oid,
    )
    if unknown:
        pause(c, a, "Ungeklärte Ausführung " + oid, True)
    from app.modules.trading.protection import monitor

    bought = o["side"] == "BUY" and done > o["filled"]
    released = o["side"] == "SELL" and new == "FINAL" and done < o["qty"]
    if not replacing:
        monitor(c, a, o if bought or released else None)
    if new != o["state"] or done != o["filled"]:
        event(
            c,
            a,
            "order.status.changed",
            dict(status=status, state=new, filled=done, exchange_time=exchange_time),
            oid,
        )


def cancel_entries(c, a, oid=None):
    ids = []
    for o in pending(c, a):
        if o["side"] != "BUY" or (oid and oid != o["id"]):
            continue
        if o["state"] == "RESERVED":
            void(c, a, o, "Storniert")
        elif o["state"] in ("OPEN", "PARTIAL"):
            sql(c, "update orders set state='CANCEL_PENDING' where id=:i", i=o["id"])
            ids.append(job(c, a, "cancel", dict(id=o["id"])))
    return ids
