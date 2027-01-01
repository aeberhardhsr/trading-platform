from app.core.db import dec, doc, job, now, one, require, uid
from app.core.domain import floor
from app.modules.trading.book import market, pause, reserve, snapshot


def uncovered(s, bot, symbol):
    qty = sum(r["qty"] for r in s["positions"] if r["owner"] == bot and r["asset"] == symbol[:-4])
    for o in s["orders"]:
        if o["side"] == "SELL" and o["symbol"] == symbol and bot in o["plan"]["parts"]:
            qty -= dec(o["plan"]["parts"][bot]) * (o["qty"] - o["filled"]) / o["qty"]
    return qty


def gaps(s):
    return [
        (row["owner"], row["asset"] + "USDT")
        for row in s["positions"]
        if row["asset"] != "USDT" and uncovered(s, row["owner"], row["asset"] + "USDT") > 0
    ]


def monitor(c, a):
    missing = gaps(snapshot(c, a))
    for bot, symbol in missing:
        pending = one(
            c,
            """select 1 from jobs where task='protect' and aid=:a
          and body->>'bot'=:bot and body->>'symbol'=:symbol and status in ('WORKING','PENDING')""",
            a=a["id"],
            bot=bot,
            symbol=symbol,
        )
        if not pending:
            job(c, a, "protect", dict(symbol=symbol, bot=bot))
    if missing:
        pause(c, a, "Schutzdeckung fehlt", True)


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
