from datetime import timedelta
from decimal import Decimal as D

import pytest
from conftest import intent

from app.core.db import put, Problem, account, claim, docs, enc, engine, finish, job, now, one, sql
from app.core.domain import Group, group_limit, size
from app.modules.research.research import Profile, budget
from app.modules.trading.book import book, market, pause, prepare, reserve, snapshot, update_order


def test_paused_exit(db):
    with engine().begin() as c:
        book(c, db, "start", "BTC", D(10), "fill", "b")
        pause(c, db, "Manuell")
        assert not reserve(c, intent(db))
        o = reserve(c, dict(intent(db, "sell"), side="SELL"))
        assert prepare(c, o["id"], 0) and not reserve(c, dict(intent(db, "second"), side="SELL"))
        assert not reserve(c, dict(intent(db, "cross"), aid="live-01"))


def test_expiry(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        assert not prepare(c, oid, 0, lambda: now() + timedelta(minutes=2))
        assert not prepare(c, oid, 0) and snapshot(c, db)["reserved"] == 0
        oid = reserve(c, intent(db, "changed"))["id"]
        sql(c, "update orders set qty=qty+1 where id=:i", i=oid)
        assert not prepare(c, oid, 0)


def test_market_rules(db):
    with engine().begin() as c:
        for body in [dict(bid="11"), dict(ask="20"), dict(status="HALT"), dict(drift=4)]:
            sql(
                c,
                "update markets set body=body||cast(:b as jsonb)",
                b=enc(dict({"bid": "10", "ask": "10", "status": "TRADING"}, **body)),
            )
            with pytest.raises(Problem):
                market(c, "BTCUSDT", db["policy"], now())
        with pytest.raises(Problem, match="max_age"):
            market(c, "BTCUSDT", db["policy"], now() + timedelta(seconds=70))


def test_group_weights(db):
    with engine().begin() as c:
        from app.web.actions import validate

        groups = docs(c, db, "risk-groups")
        assert sorted(group_limit(8000, Group(**r["body"])) for r in groups) == [1200, 2800, 4000]
        with pytest.raises(Problem):
            validate(c, db, "risk-groups", dict(groups[0]["body"], weight=1), "other")
        assert group_limit(8000, Group(**dict(groups[0]["body"], factor=0))) == 0
        assert size(D(100), D(4), D(1)) == 20
        with pytest.raises(Problem):
            size(1, 0, 1)


def test_fees(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        prepare(c, oid, 0)
        update_order(c, oid, "PARTIAL", [dict(id=1, qty=4, price="9.99", fee=".15", asset="USDT")], 4)
        assert snapshot(c, db)["reserved"] == D("60.06")
        update_order(c, oid, "CANCELED", [], 4)
        assert snapshot(c, db)["cash"] == D("9959.89") and snapshot(c, db)["reserved"] == 0
        from app.modules.portfolio.report import report

        r = report(c, db)
        assert r["fees"] == D(".15") and r["lots"][0]["average"] == D("9.99")


def test_task_failure(db):
    with engine().begin() as c:
        i = job(c, db, "feed", {})
        for _ in range(4):
            finish(c, claim(c, ["feed"]), "error", True)
            sql(c, "update jobs set lease=now()")
        assert not claim(c, ["feed"]) and one(c, "select * from jobs where id=:i", i=i)["status"] == "FAILED"


def test_cost_concurrency(db):
    from concurrent.futures import ThreadPoolExecutor

    p = Profile(
        name="test",
        model="gpt-6-luna",
        provider="OpenAI",
        task="Bericht",
        cloud=True,
        daily=100,
        monthly=100,
        price=".001",
        context=90,
        output=10,
    )

    def attempt(i):
        try:
            with engine().begin() as c:
                budget(c, account(c), p, str(i))
            return 1
        except Problem:
            return 0

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(attempt, [1, 2])) == 1


def test_watchdog_cold_start(db):
    from app.modules.operations.release import restart
    from app.workers.runner import check_sync

    with engine().begin() as c:
        sql(c, "update accounts set sync=now()-interval '1 day' where current_run")
        check_sync(c, "PAPER", 0)
        restart(c, account(c))
        check_sync(c, "PAPER", 10)
        assert account(c)["state"] == "READY"
        sql(c, "update accounts set sync=now()-interval '121 seconds' where current_run")
        check_sync(c, "PAPER", 11)
        assert account(c)["hard"]
        restart(c, account(c))
        assert account(c)["hard"]

def test_paper_total_all_accounts(db):
    p = Profile(
        name="test", model="gpt-6-luna", provider="OpenAI",
        task="Bericht", cloud=True, daily=100, monthly=100,
        price=".001", context=90, output=10,
    )
    with engine().begin() as c:
        a = account(c)
        sql(c, "insert into accounts(id, mode, state, enabled, sync, current_run) values ('other', 'PAPER', 'READY', true, now(), false)")
        other = dict(a, id="other")
        put(c, other, "costs", "outside",
            dict(task="Bericht", provider="Ollama", estimate="7", actual="1"), "DONE")
        sql(c, "set local role gateway")
        with pytest.raises(Problem):
            budget(c, a, p, "blocked")
        sql(c, "update docs set created = :old where kind='costs' and aid='other'",
            old=now() - timedelta(days=32))
        budget(c, a, p, "accepted")
    