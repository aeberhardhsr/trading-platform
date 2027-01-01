import os

import pytest

from app.core.db import MODES, account, dec, enc, engine, now, put, sql
from app.core.domain import TEMPLATES, Bot, Group
from app.integrations.market import quote
from app.modules.trading.book import book


def defaults(c, a):
    p = dict(
        uid="test",
        fingerprint="synthetic",
        protection="STOP_LOSS_LIMIT",
        cap="8000",
        reserve="2000",
        percent="0",
        buffer="50",
        asset="4000",
        cluster="8000",
        fee=".001",
        deviation=".01",
        max_age=60,
        filter_age=86400,
        spread=".01",
        drift=2,
        loss="500",
        drawdown=".15",
    )
    sql(c, "update accounts set policy=:p where id=:i", p=enc(p), i=a["id"])
    a["policy"] = p
    for key, name, weight in [
        ("safe", "Defensiv", ".50"),
        ("normal", "Ausgewogen", ".35"),
        ("growth", "Dynamisch", ".15"),
    ]:
        g = Group(
            name=name,
            weight=dec(weight),
            limit=8000 * dec(weight),
            positions=10,
            asset=dec(4000),
            risk=dec(500),
            loss=dec(500),
            drawdown=dec(".15"),
            turnover=dec(50000),
            cooldown=30,
            phase_factors={
                "NORMAL": dec(1),
                "ILLIQUID": dec(0),
                "VOLATILE": dec(".5"),
                "UNKNOWN": dec(0),
                "TREND": dec(1),
            },
            symbols=["BTCUSDT", "ETHUSDT"],
            strategies=list(TEMPLATES),
        )
        put(c, a, "risk-groups", key, g.model_dump())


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


class FillBroker:
    mode = "TESTNET"

    def __init__(self, quantity):
        self.quantity = quantity

    def send(self, order):
        qty = self.quantity
        return dict(
            status="FILLED" if qty == order["qty"] else "EXPIRED",
            executedQty=qty,
            fills=[dict(tradeId=1, qty=qty, price=order["price"], commissionAsset="USDT", commission=0)]
            if qty
            else [],
        )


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
                e=m == "TESTNET",
            )
    with engine().begin() as c:
        a = setup(c)
    return a
