from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal as D

import pytest
from conftest import intent

from app.core.db import account, claim, engine, job, one, sql
from app.core.domain import allocate, capacity, performance
from app.modules.trading.book import book, cancel_entries, pause, prepare, reserve, snapshot, update_order


def test_at24():
    assert capacity(10000, 8000, 2000, 3000, 1000, 6300, 300, 50) == (8000, 3950)


def test_at02(db):
    with engine().begin() as c:
        pause(c, db, "Verlust", True)
        for _ in range(2):
            book(c, db, "deposit", "USDT", D(5000), "flow", other="external")
        s = snapshot(c, db)
        assert (s["equity"], s["budget"], s["net"]) == (15000, 8000, 0) and account(c)["hard"]


def test_at04(db):
    with engine().begin() as c:
        sql(c, "update accounts set policy=policy||'{\"cap\": 200}'::jsonb")

    def attempt(i):
        with engine().begin() as c:
            return reserve(c, intent(db, str(i), "8"))

    with ThreadPoolExecutor(2) as pool:
        rows = list(pool.map(attempt, [1, 2]))
    assert all(rows) and D(99) < sum(r["reserved"] for r in rows) <= 100


def test_at07(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        assert prepare(c, oid, 0)

        def f(n):
            return dict(id=str(n), qty=str(n), price="10", fee=".1", asset="USDT")

        update_order(c, oid, "PARTIALLY_FILLED", [f(4)], 4)
        assert cancel_entries(c, db)
        for _ in range(2):
            update_order(c, oid, "CANCELED", [f(4), f(2)], 6)
        update_order(c, oid, "NEW", [], 0)
        s = snapshot(c, db)
        assert s["invested"] == 60 and s["cash"] == D("9939.8") and not s["reserved"]
        assert one(c, "select * from orders")["state"] == "FINAL"


def test_at21(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        sql(c, "update markets set body=body||'{\"minimum\": 200}'::jsonb")
        assert prepare(c, oid, 0) is None
        assert "Mindestwert" in one(c, "select * from orders")["reason"]


def test_outbox(db):
    with pytest.raises(RuntimeError), engine().begin() as c:
        job(c, db, "foo", {})
        book(c, db, "bad", "USDT", D(123), "flow")
        raise RuntimeError
    with engine().begin() as c:
        assert not claim(c, ["foo"]) and snapshot(c, db)["equity"] == 10000
        job(c, db, "foo", {})
        a = claim(c, ["foo"])
        assert not claim(c, ["foo"])
        sql(c, "update jobs set lease=now()-interval '70 seconds'")
        assert a["token"] != claim(c, ["foo"])["token"]


def test_math():
    assert performance([(D(10000), 0), (D(10500), 500), (D(10465), 0)])["net"] == -35
    rows = [("a", 1, D(6)), ("b", 1, D(6))]
    assert allocate(rows, D(5), D(1)) == allocate(rows[::-1], D(5), D(1)) == {"a": 3, "b": 2}
