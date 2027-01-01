import os

import pytest

from app.core.db import MODES, account, engine, now, put, sql
from app.core.domain import Bot
from app.integrations.market import quote
from app.modules.operations.release import defaults
from app.modules.trading.book import book


def setup(c, amount="10000"):
    from decimal import Decimal

    a = account(c)
    defaults(c, a)
    book(c, a, "first", "USDT", Decimal(amount), "flow", other="external")
    bot = Bot(name="Test", strategy="trend", group="safe", symbol="BTCUSDT", budget="4000", stop=".05")
    put(c, a, "bots", "b", bot.model_dump(), "RUNNING")
    quote(
        c,
        "BTCUSDT",
        dict(
            bid="10",
            ask="10",
            liquidity="10000",
            revision="1",
            status="TRADING",
            types=["LIMIT", "STOP_LOSS_LIMIT"],
            tick=".01",
            step=".001",
            minQty=".001",
            maxQty="1000",
            minimum="1",
        ),
    )
    return a


def intent(a, ref="abc", qty="10"):
    return dict(
        mode=a["mode"],
        aid=a["id"],
        version=a["version"],
        origin=ref,
        side="BUY",
        symbol="BTCUSDT",
        price="10",
        parts={"b": qty},
        versions={"b": 1},
        until=now().timestamp() + 60,
    )


@pytest.fixture
def db():
    assert os.getenv("ISOLATED") == "1" and os.environ["DB_ROLE"] == "postgres"
    for m in MODES:
        with engine(m).begin() as c:
            sql(
                c,
                "truncate accounts,users,control,markets,ticks,failures,commands,pulses,connection_settings cascade",
            )
            sql(c, "insert into control(singleton) values(true)")
            sql(
                c,
                "insert into accounts(id,mode,state,enabled,sync) values(:id,:m,'READY',:e,now())",
                id=m.lower() + "-01",
                m=m,
                e=m == "PAPER",
            )
    with engine().begin() as c:
        a = setup(c)
    return a
