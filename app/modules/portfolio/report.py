"""Weighted average accounting. Internal quantity moves carry the original basis."""

from decimal import Decimal as D

from app.core.db import allrows, dec, doc, put


def accounting(rows, prices):
    lots: dict[tuple, list] = {}
    realized: dict[tuple, D] = {}
    missing = []
    fees = turnover = D(0)

    def lot(owner, asset):
        return lots.setdefault((owner, asset), [D(0), D(0)])

    def take(owner, asset, qty):
        position = lot(owner, asset)
        if position[0] < qty:
            missing.append(asset)
            return D(0)
        basis = position[1] * qty / position[0] if position[0] else D(0)
        position[0] -= qty
        position[1] -= basis
        return basis

    values = {(r["ref"], r["owner"]): r["amount"] for r in rows if r["kind"] == "trade"}
    for r in rows:
        kind = r["kind"]
        q = r["amount"]
        owner, asset = r["owner"], r["asset"]
        key = owner, asset
        if kind == "internal":
            cost = take(r["counterparty"], asset, q)
            lot(owner, asset)[0] += q
            lot(owner, asset)[1] += cost
        if kind == "fill":
            value = values.get((r["ref"], owner))
            if value is None:
                missing.append(asset)
                continue
            turnover += abs(value)
            if q > 0:
                lot(owner, asset)[0] += q
                lot(owner, asset)[1] -= value
            else:
                realized[key] = realized.get(key, D(0)) + value - take(owner, asset, -q)
        if kind == "fee":
            rate = r.get("rate")
            if asset == "USDT":
                rate = 1
            if rate is None:
                missing.append(asset)
            else:
                fees -= q * rate
            if asset != "USDT" and lot(owner, asset)[0] >= -q:
                take(owner, asset, -q)
    positions = []
    for (owner, asset), (qty, cost) in lots.items():
        positions.append(
            dict(
                owner=owner,
                asset=asset,
                qty=qty,
                basis=cost,
                average=cost / qty if qty else None,
                realized=realized.get((owner, asset), 0),
                unrealized=qty * prices[asset] - cost if asset in prices else None,
            )
        )
    return dict(lots=positions, turnover=turnover, fees=fees, missing=sorted(set(missing)))


def report(c, a):
    prices = {x["symbol"][:-4]: dec(x["body"]["bid"]) for x in allrows(c, "select * from quotes_current")}
    rows = allrows(
        c,
        """select l.*,f.rate from ledger l left join fills f on f.aid=l.aid and l.kind='fee' and l.ref=f.symbol||'-'||f.trade where l.aid=:a and l.kind in ('fill','trade','internal','fee') order by seq""",
        a=a["id"],
    )
    return accounting(rows, prices)


def close_day(c, a, day):
    prior = doc(c, a, "reports", day)
    rows = allrows(
        c,
        "select asset,kind,sum(amount) total from ledger where aid=:a and created::date=cast(:day as date) group by asset,kind order by asset,kind",
        a=a["id"],
        day=day,
    )
    outcomes = allrows(
        c,
        "select kind,body from events where aid=:a and kind in ('risk.decision.recorded','performance.changed','reconciliation.failed','safety.locked') and created::date=cast(:day as date) order by seq",
        a=a["id"],
        day=day,
    )
    snapshots = [e["body"]["after"] for e in outcomes if e["kind"] == "performance.changed"]
    net = dec(snapshots[-1]["net"]) - dec(snapshots[-1]["base"]) if snapshots else None
    costs = sum(
        dec(r["body"].get("actual", 0))
        for r in allrows(
            c,
            "select body from docs where aid=:a and kind='costs' and created::date=cast(:day as date)",
            a=a["id"],
            day=day,
        )
    )
    result = dict(
        day=day,
        totals=rows,
        net=net,
        cost=costs,
        economic=net - costs if net is not None else None,
        risks=snapshots[-1] if snapshots else {},
        rejected=sum(e["body"].get("decision") == "REJECT" for e in outcomes),
        differences=[e["body"] for e in outcomes if e["kind"] == "reconciliation.failed"],
    )
    from app.core.db import enc

    if not prior or enc(prior["body"]) != enc(result):
        return put(c, a, "reports", day, result, "CLOSED", (prior or {}).get("version"))
    return prior
