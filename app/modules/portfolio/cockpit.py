"""Account-scoped presentation data. No feed, model or trading calls."""

from collections import defaultdict
from datetime import datetime, timedelta
from decimal import Decimal as D
from zoneinfo import ZoneInfo

from app.core.db import allrows, dec, now, one
from app.core.intervals import FRAMES, close_time
from app.modules.operations.release import checks
from app.modules.trading.protection import confirmed

SPANS = {
    "1h": ("1 Std.", 1),
    "1d": ("24 Std.", 24),
    "7d": ("7 T.", 168),
    "30d": ("30 T.", 720),
    "all": ("Alle", None),
}


def history(c, aid, since, until, metric):
    # Keep extremes and endpoints in each time bucket, even on long runs.
    return allrows(
        c,
        """
        select created,value from (with samples as (
          select created,seq,cast(body->'after'->>:metric as numeric) as value
          from events where aid=:aid and kind='performance.changed'
            and created between coalesce(cast(:since as timestamptz),'-infinity') and :until
            and body->'after'->>:metric is not null
        ), timed as (
          select *,floor(150*extract(epoch from created-min(created) over ()) /
            greatest(1,extract(epoch from cast(:until as timestamptz)-min(created) over ()))) as bucket
          from samples
        ), ranked as (
          select *,min(value) over w as low,max(value) over w as high,
             row_number() over (partition by bucket,value order by created,seq) as first_value_at,
             row_number() over (partition by bucket order by created desc,seq desc) as last_at
          from timed window w as (partition by bucket)
        )
        select created,value,seq from ranked
        where last_at=1 or (first_value_at=1 and value in (low,high)) or created=(select min(created) from samples)
        ) as extrema order by created,seq
    """,
        aid=aid,
        since=since,
        until=until,
        metric=metric,
    )


def chart(rows, zone="UTC"):
    if len(rows) < 2 or rows[-1][0] <= rows[0][0]:
        return None
    start, end = rows[0][0], rows[-1][0]
    duration = end - start
    lowest, highest = min(v for _, v in rows), max(v for _, v in rows)
    mid = (highest + lowest) / 2
    extent = max((highest - lowest) * D("0.6"), D("0.04"))
    low, high = mid - extent, mid + extent
    coords = [(1000 * ((t - start) / duration), 250 * (high - value) / (high - low)) for t, value in rows]
    fmt = "%H:%M" if duration < timedelta(days=1) else "%d.%m."
    return dict(
        points=" ".join(f"{x:.2f},{y:.2f}" for x, y in coords),
        samples=[
            (round(x, 2), round(float(y), 2), t.isoformat(), str(value))
            for (x, y), (t, value) in zip(coords, rows)
        ],
        labels=[(start + duration * i / 4).astimezone(ZoneInfo(zone)).strftime(fmt) for i in range(5)],
        ticks=[high - (high - low) * i / 4 for i in range(5)],
        last=rows[-1][1],
        first=rows[0][1],
        delta=rows[-1][1] - rows[0][1],
        start=start,
        end=end,
        high=highest,
        low=lowest,
    )


def allocation(s, quotes):
    if s["missing"] or not s["equity"] or s["equity"] < 0:
        return []
    values = defaultdict(D)
    values["USDT"] = s["cash"]
    for row in s["positions"]:
        if row["asset"] != "USDT":
            price = quotes.get(row["asset"] + "USDT")
            if not price:
                return []
            values[row["asset"]] += row["qty"] * dec(price["body"]["bid"])
    if any(v < 0 for v in values.values()) or abs(sum(values.values()) - s["equity"]) > D("0.005"):
        return []
    items = sorted(((k, v) for k, v in values.items() if v), key=lambda pair: -pair[1])
    if len(items) > 5:
        items = items[:4] + [("Weitere", sum(v for _, v in items[4:]))]
    result = []
    offset = D(0)
    for name, value in items:
        pct = 100 * value / s["equity"]
        result.append(dict(name=name, value=value, pct=pct, offset=offset))
        offset += pct
    return result


def market_rows(c, aid, quotes, instant, max_age):
    candles = allrows(
        c,
        """
        select distinct on (symbol,stamp) symbol,stamp,body->>'close' as price from ticks
        where aid=:aid and frame='1h' and stamp>=:cutoff and stamp<=:last
          and body->>'closed'='true' and body->>'close' is not null
        order by symbol,stamp,revision desc
    """,
        aid=aid,
        cutoff=instant - timedelta(hours=26),
        last=instant - timedelta(hours=1),
    )
    prices = defaultdict(list)
    for r in candles:
        prices[r["symbol"]].append((r["stamp"] + timedelta(hours=1), dec(r["price"])))
    rows = []
    for symbol, m in quotes.items():
        age = int((instant - m["seen"]).total_seconds())
        body = m["body"]
        bid, ask = dec(body["bid"]), dec(body["ask"])
        status = "Lücke" if m["gap"] else "Veraltet" if not 0 <= age <= max_age else body["status"]
        series = prices[symbol]
        ref = next(
            (v for t, v in reversed(series) if timedelta(hours=24) <= instant - t < timedelta(hours=25)), None
        )
        fresh = status == "TRADING"
        delta = 100 * (bid - ref) / ref if fresh and ref and ref > 0 else None
        line = [(t, v) for t, v in series if instant - t <= timedelta(hours=24)]
        if fresh:
            line.append((instant, bid))
        complete = all(b[0] - a[0] <= timedelta(hours=1) for a, b in zip(line, line[1:]))
        rows.append(
            dict(
                symbol=symbol,
                age=age,
                status=status,
                bid=bid,
                ask=ask,
                delta=delta,
                trend=chart(line) if fresh and complete else None,
            )
        )
    return rows


def bot_activity(c, a, s, cockpit):
    rows = allrows(
        c,
        """
        select b.id, b.state, b.body, g.state as group_state,
               sig.created as signal_at, sig.body->>'reason' as signal,
               sig.body->'input'->>'stamp' as candle, sig.body->'input'->>'frame' as frame,
               risk.body->>'reason' as rejection, o.state as order_state, o.reason as result,
               trade.created as trade_at, trade.oid, trade.side, trade.price,
               err.body->>'error' as error
        from docs b
        left join docs g on g.aid=b.aid and g.kind='risk-groups' and g.id=b.body->>'group'
        left join lateral (
            select seq,created,body from events where aid=b.aid and kind='signal.created'
                and body->>'bot'=b.id order by seq desc limit 1
        ) sig on true
        left join lateral (
            select ref,body from events where aid=b.aid and kind='risk.decision.recorded'
                and seq>sig.seq and body->'intent'->'parts' ? b.id
                and body->'intent'->>'side'=sig.body->>'reason'
                and coalesce(body->'intent'->>'type','LIMIT')='LIMIT'
                and (sig.body->>'origin' is null or body->'intent'->>'origin' in
                    (concat(sig.body->>'origin',sig.body->>'reason'),concat(sig.body->>'origin','SELL-',b.id)))
                order by seq desc limit 1
        ) risk on true
        left join orders o on o.aid=b.aid and o.id=risk.ref
        left join lateral (
            select f.created,f.oid,f.price,t.side from fills f join orders t on t.id=f.oid and t.aid=f.aid
                where f.aid=b.aid and t.plan->'parts' ? b.id order by f.created desc,f.trade desc limit 1
        ) trade on true
        left join lateral (
            select body from events where b.state='ERROR' and aid=b.aid and kind='bot.error'
                and ref=b.id order by seq desc limit 1
        ) err on true
        where b.aid=:aid and b.kind='bots' order by b.body->>'name', b.id
    """,
        aid=a["id"],
    )
    instant = cockpit["instant"]
    markets = {m["symbol"]: m["status"] for m in cockpit["markets"]}
    entry = None
    if not a["enabled"] or a["state"] != "READY" or a["hard"]:
        entry = a["reason"] or "Konto nicht freigegeben"
    elif errors := checks(a, instant):
        entry = ", ".join(errors)
    elif not confirmed(s):
        entry = "Schutzdeckung oder Auftragsstatus unbestätigt"
    for row in rows:
        bot = row["body"]
        market = markets.get(bot["symbol"], "Kurs fehlt")
        if row["state"] != "RUNNING":
            reason = row["error"] or {
                "WARMING_UP": "Sammelt Kursdaten",
                "PAUSED": "Bot pausiert",
                "DRAFT": "Bot noch nicht gestartet",
            }.get(row["state"], "Bot inaktiv")
        elif entry:
            reason = "Einstiege gesperrt · " + entry
        elif row["group_state"] != "ACTIVE":
            reason = "Risikogruppe nicht aktiv"
        elif market != "TRADING":
            reason = "Marktdaten · " + market
        elif bot.get("profile") != "RULES":
            reason = "Manuelle Freigabe" if bot.get("profile") == "REVIEW" else "Laborbetrieb"
        elif not row["signal_at"]:
            reason = "Noch kein Signal"
        elif (
            row["candle"]
            and row["frame"] in FRAMES
            and instant
            > close_time(close_time(datetime.fromisoformat(row["candle"]), row["frame"]), row["frame"])
            + timedelta(minutes=1)
        ):
            reason = "Signal überfällig · Kursdaten und Betrieb prüfen"
        else:
            reason = None
        row["blocker"] = reason
        if row["signal"] == "HOLD":
            row["outcome"] = "Kein Handel vorgesehen"
        elif row["rejection"]:
            row["outcome"] = "Abgelehnt · " + row["rejection"]
        elif row["order_state"]:
            row["outcome"] = {
                "WAITING_STOP": "Wartet auf Schutzstorno",
                "RELEASING": "Schutzstorno läuft",
                "VOID": "Verworfen · " + (row["result"] or "–"),
            }.get(row["order_state"], row["result"] or row["order_state"])
    return rows


def overview(c, a, s, assets, metrics, query, zone="UTC"):
    instant = now()
    span = query.get("span", "1d")
    if span not in SPANS:
        span = "1d"
    hours = SPANS[span][1]
    since = instant - timedelta(hours=hours) if hours else None
    metric = "net" if query.get("curve") == "net" else "equity"
    rows = [(r["created"], dec(r["value"])) for r in history(c, a["id"], since, instant, metric)]
    if s[metric] is not None:
        rows.append((instant, s[metric]))
    day = None
    if metrics and s["net"] is not None:
        base = metrics.get("base") if metrics.get("day") == str(instant.date()) else metrics.get("net")
        if base is not None:
            day = s["net"] - dec(base)
    cutoff = instant - timedelta(days=30)
    stats = one(
        c,
        """select count(*) as runs,
       count(*) filter(where body->>'validation'='VALID') as validated
       from docs where aid=:aid and kind='model-runs' and created>=:cutoff and created<:instant""",
        aid=a["id"],
        cutoff=cutoff,
        instant=instant,
    )
    quotes = {row["symbol"]: row for row in assets}
    markets = market_rows(c, a["id"], quotes, instant, a["policy"].get("max_age", 0))
    return dict(
        span=span,
        spans=SPANS,
        metric=metric,
        curve=chart(rows, zone),
        day_start=instant.replace(hour=0, minute=0, second=0, microsecond=0),
        today=day,
        stats=stats,
        runs_since=cutoff,
        allocation=allocation(s, quotes),
        markets=markets,
        instant=instant,
        stale=any(r["status"] != "TRADING" for r in markets),
    )
