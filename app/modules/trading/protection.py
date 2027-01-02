from app.core.db import allrows, dec, doc, job, now, one, require, uid
from app.core.domain import floor
from app.modules.trading.book import market, pause, reserve, snapshot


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


def monitor(c, a, changed_order=None):
    missing = [p for p in positions_with_coverage(snapshot(c, a)) if p["missing"]]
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
        if not pending:
            # Keep the observed gap even if the worker covers it before the page opens.
            if changed_order and changed_order["symbol"] == symbol and bot in changed_order["plan"]["parts"]:
                position.update(order=changed_order["id"], side=changed_order["side"])
            job(c, a, "protect", position)
    if missing:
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
    return reserve(c, intent)
