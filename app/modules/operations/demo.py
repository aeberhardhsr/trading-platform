from datetime import timedelta
from decimal import Decimal

from app.core.db import account, doc, engine, job, now, put, require
from app.core.domain import Bot
from app.integrations.market import candle, quote
from app.modules.operations.release import new_run
from app.modules.trading.book import alert, book


def seed(c):
    a = account(c)
    require(a["mode"] == "PAPER" and a["enabled"], "Demo nur in PAPER")
    if doc(c, a, "demo", "seed"):
        return a
    a = new_run(c, a, "PAPER-Demo")
    put(c, a, "demo", "seed", {"scenario": "Gegensignale"})
    book(c, a, "demo-1", "USDT", Decimal(10000), "flow", other="external")
    book(c, a, "demo-2", "BTC", Decimal(".005"), "fill", "grid")
    book(c, a, "demo-2", "USDT", Decimal("-450"), "trade", "grid")
    for key, name, strategy, budget in [
        ("grid", "Alpenraster", "grid", 500),
        ("trend", "Nordlicht", "trend", 1600),
        ("mom", "Impuls", "momentum", 900),
    ]:
        bot = Bot(
            name=name,
            strategy=strategy,
            group="safe",
            symbol="BTCUSDT",
            budget=Decimal(budget),
            stop=Decimal(".05"),
        )
        put(c, a, "bots", key, bot.model_dump(), "RUNNING")
    quote(
        c,
        "BTCUSDT",
        dict(
            status="TRADING",
            types=["LIMIT", "STOP_LOSS_LIMIT"],
            revision="demo-1",
            step=".00001",
            tick=".01",
            minimum="5",
            minQty=".00001",
            maxQty="100",
            bid="99990",
            ask="100000",
            liquidity="1",
            drift="0",
            source="Demo",
        ),
    )
    stamp = now().replace(second=0, microsecond=0)
    for n in range(24):
        candle(
            c,
            "BTCUSDT",
            "15m",
            stamp - timedelta(minutes=15 * (24 - n)),
            dict(close=str(88500 + 500 * n), closed=True, volume="50"),
            True,
        )
    job(
        c,
        a,
        "cycle",
        dict(symbol="BTCUSDT", frame="15m", stamp=(stamp - timedelta(minutes=15)).isoformat(), demo=True),
    )
    for source in ("Agentur A", "Agentur B"):
        job(
            c,
            a,
            "article",
            dict(
                source=source,
                external="1",
                text="Virtueller Markttest BTC",
                published=stamp.isoformat(),
                license="LOCAL",
            ),
        )
    alert(c, a, "Demomeldung – Preisbewegung prüfen", "demo", "WARNING")
    return a


if __name__ == "__main__":
    with engine().begin() as c:
        seed(c)
