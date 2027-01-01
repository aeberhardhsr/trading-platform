"""Owner-reviewed, price limited exits. The risk worker still reserves each order."""

from datetime import timedelta
from decimal import Decimal

from pydantic import Field

from app.core.db import Problem, digest, doc, event, job, now, one, require, uid
from app.core.domain import Strict
from app.modules.trading.book import order_plan, snapshot


class Sale(Strict):
    bot: str = Field(min_length=1)
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(gt=0)


class Reduction(Strict):
    items: list[Sale] = Field(min_length=1, max_length=100)
    confirm: str | None = None
    preview: str | None = None


def reduce_positions(c, a, user, data, preview):
    request = Reduction(**data)
    actor = user["name"]
    key = uid() if preview else request.preview
    require(
        key and len({i.bot for i in request.items}) == len(request.items), "Vorschau fehlt oder Bot doppelt"
    )
    at = now()
    positions = snapshot(c, a)["positions"]
    rows = []
    for item in request.items:
        bot = doc(c, a, "bots", item.bot)
        require(bot, "Unbekannter Bot")
        symbol = bot["body"]["symbol"]
        held = sum(
            (r["qty"] for r in positions if r["owner"] == item.bot and r["asset"] == symbol[:-4]), Decimal(0)
        )
        require(0 < item.quantity <= held, "Menge übersteigt Bestand")
        row = dict(
            bot=item.bot,
            symbol=symbol,
            held=held,
            requested=item.quantity,
            minimum=item.price,
            version=bot["version"],
        )
        try:
            plan = order_plan(
                c,
                a,
                dict(
                    mode=a["mode"],
                    aid=a["id"],
                    version=a["version"],
                    until=at.timestamp() + 30,
                    side="SELL",
                    parts={item.bot: item.quantity},
                    symbol=symbol,
                    price=item.price,
                    versions={item.bot: bot["version"]},
                ),
                at,
            )
            row.update(
                quantity=plan["qty"],
                price=plan["price"],
                remaining=held - plan["qty"],
                fee=plan["qty"] * plan["price"] * plan["fee"],
                filters=plan["filters"],
                status="PRÜFBAR",
            )
        except Problem as exc:
            row.update(quantity=Decimal(0), remaining=held, status="OFFEN", reason=str(exc))
        rows.append(row)
    signature = digest([actor, a["id"], a["version"], rows])
    if preview:
        event(c, a, "reduction.preview", dict(signature=signature, rows=rows), key, actor)
        return dict(preview=key, rows=rows, expires=at + timedelta(minutes=2))
    require(request.confirm == a["id"], "Kontokürzel bestätigen")
    valid = one(
        c,
        """select 1 from events where aid=:a and kind='reduction.preview' and ref=:k and actor=:u
    and created>now()-interval '2 minutes' and body->>'signature'=:s
    and not exists(select 1 from events where aid=:a and kind='reduction.requested' and ref=:k)""",
        a=a["id"],
        k=key,
        u=actor,
        s=signature,
    )
    require(valid, "Vorschau verbraucht, abgelaufen oder verändert. Erneut prüfen.", 409)
    for row in rows:
        if row["quantity"] > 0:
            bot_id = row["bot"]
            row["job"] = job(
                c,
                a,
                "risk",
                dict(
                    symbol=row["symbol"],
                    wants={bot_id: -row["quantity"]},
                    limit=row["price"],
                    versions={bot_id: row["version"]},
                    origin=uid(),
                    version=a["version"],
                    until=at.timestamp() + 30,
                ),
            )
            row["status"] = "ANGEFORDERT"
    event(c, a, "reduction.requested", dict(rows=rows), key, actor)
    return dict(id=key, rows=rows)
