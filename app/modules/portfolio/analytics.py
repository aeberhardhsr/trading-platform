from datetime import datetime

from app.core.db import allrows, dec, doc, event, now, one, put, require, sql


def rate(c, a, body):
    value = dec(body["rate"])
    t = datetime.fromisoformat(body["asof"])
    require(
        value > 0 and t.tzinfo and t <= now() and body.get("source"), "Kurs, Quelle und UTC-Zeit erforderlich"
    )
    return put(
        c,
        a,
        "fx",
        "CHF",
        dict(rate=value, asof=t, source=body["source"]),
        "ACTIVE",
        (doc(c, a, "fx", "CHF") or {}).get("version"),
    )


def chf(c, a, equity):
    r = doc(c, a, "fx", "CHF")
    if not r or equity is None:
        return None
    body = r["body"]
    return dict(
        value=equity * dec(body["rate"]),
        age=int((now() - datetime.fromisoformat(body["asof"])).total_seconds()),
        **body,
    )


def reference_fills(o, d):
    buy = o["side"] == "BUY"
    price = dec(d["ask" if buy else "bid"])
    if d["status"] != "TRADING" or (price > o["price"] if buy else price < o["price"]):
        return []
    qty = min(o["qty"] - o["filled"], dec(d["liquidity"]))
    if qty <= 0 or (o["plan"].get("time_in_force") == "FOK" and qty < o["qty"] - o["filled"]):
        return []
    return [
        dict(
            id=o["id"] + str(o["filled"]),
            qty=qty,
            price=price,
            asset="USDT",
            fee=price * qty * dec(o["plan"]["fee"]),
        )
    ]


def shadow(c, a, o):

    market = one(c, "select * from quotes_current where symbol=:s", s=o["symbol"])
    if not market or o["plan"]["intent"].get("type") == "STOP_LOSS_LIMIT":
        return
    fills = reference_fills(o, market["body"])
    put(
        c,
        a,
        "shadow",
        o["id"],
        dict(
            symbol=o["symbol"],
            origin=o["origin"],
            price=o["price"],
            decision=o["created"],
            latency_ms=(now() - o["created"]).total_seconds() * 1000,
            virtual=fills,
        ),
    )


def compare(c, a, oid):
    study = doc(c, a, "shadow", oid)
    if not study:
        return {}
    actual = allrows(
        c, "select qty,price,fee,asset,created from fills where oid=:oid order by created", oid=oid
    )
    return dict(**study["body"], actual=actual)


def cleanup(c, a, days, confirm):
    require(isinstance(days, int) and days > 0, "Aufbewahrung in Tagen angeben")
    from app.core.db import digest

    rows = allrows(
        c,
        "select id,version from docs where aid=:a and kind='news' and body->>'text' is not null and created<now()-interval '1 day'*:d",
        a=a["id"],
        d=days,
    )
    referenced = {
        ref
        for record in allrows(
            c,
            "select body from docs where aid=:a and kind='events' and state not in ('EXPIRED','RETRACTED')",
            a=a["id"],
        )
        for ref in record["body"].get("evidence", [])
    }
    keys = sorted(r["id"] for r in rows if r["id"] + "." + str(r["version"]) not in referenced)
    preview = digest([a["id"], days, keys])
    if confirm:
        require(
            confirm == preview
            and one(
                c,
                "select 1 from events where aid=:a and kind='retention.preview' and ref=:p and created>now()-interval '5 minutes'",
                a=a["id"],
                p=preview,
            ),
            "Vorschau wiederholen",
        )
        sql(
            c,
            "update docs set body=body-'text' where aid=:a and kind='news' and id=any(:ids)",
            a=a["id"],
            ids=keys,
        )
        sql(
            c,
            "update docs set body=body-'sample' where aid=:a and kind='events' and state in ('EXPIRED','RETRACTED') and created<now()-interval '1 day'*:d",
            a=a["id"],
            d=days,
        )
    event(c, a, "retention.applied" if confirm else "retention.preview", dict(days=days, keys=keys), preview)
    return dict(count=len(keys), preview=preview)
