from datetime import timedelta
from decimal import Decimal as D

from conftest import intent

from app.core.db import claim, doc, engine, now, one, put, sql
from app.integrations.market import candle
from app.modules.portfolio.analytics import chf, cleanup, compare, rate, shadow
from app.modules.research.lab import freeze, run_backtest, schedule_runs
from app.modules.research.research import article
from app.modules.trading.book import prepare, reserve, update_order


def test_holdout(db):
    import pytest

    from app.core.db import Problem
    from app.core.domain import Bot
    from app.modules.research.lab import split_history

    start = now() - timedelta(days=5)
    edges = [start + timedelta(days=i) for i in range(5)]
    periods = list(zip(edges[:-1], edges[1:]))
    bars = [dict(stamp=(start + timedelta(hours=i)).isoformat()) for i in range(96)]
    with engine().begin() as c:
        bot = Bot(**doc(c, db, "bots", "b")["body"])
        sql(c, "set local role research")
        with pytest.raises(Problem):
            split_history(c, db, bot, "bad", dict(periods=periods + [periods[1]]), bars)
        windows, flag = split_history(c, db, bot, "a", dict(periods=periods), bars)
        assert flag == "ZURÜCKGEHALTEN" and len(windows) == 3 and windows[-1][1][-1] == bars[71]
        for j, status in [("b", "ERSTMALIG_AUSGEWERTET"), ("c", "BEREITS_VERWENDET")]:
            windows, flag = split_history(c, db, bot, j, dict(periods=periods, final_test=True), bars)
            assert flag == status and windows[-1][1][0] == bars[72]


def test_chf(db):
    with engine().begin() as c:
        assert chf(c, db, 100) is None
        sql(c, "set local role web")
        rate(c, db, dict(rate=".90", source="Virtual", asof=(now() - timedelta(seconds=30)).isoformat()))
        value = chf(c, db, D(100))
        assert value["value"] == 90 and value["age"] >= 30 and value["source"] == "Virtual"


def test_retention(db):
    with engine().begin() as c:
        old = article(
            c,
            db,
            dict(
                source="x",
                license="LOCAL",
                text="Historical",
                published=(now() - timedelta(days=4)).isoformat(),
            ),
        )
        sql(c, "update docs set created=now()-interval '4 days' where kind in ('news','events')")
        sql(c, "set local role web")
        preview = cleanup(c, db, 2, None)
        assert preview["count"] == 1 and doc(c, db, "news", old["id"])["body"]["text"] == "Historical"
        cleanup(c, db, 2, preview["preview"])
        assert "text" not in doc(c, db, "news", old["id"])["body"]
        assert not sql(c, "select 1 from events where body::text like '%Historical%'").scalar()
        assert sql(c, "select sum(amount) from ledger").scalar() == 10000


def test_shadow(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        shadow(c, db, prepare(c, oid, 0))
        update_order(c, oid, "FILLED", [dict(id="a", qty=10, price=10, asset="USDT", fee=".1")], 10)
        data = compare(c, db, oid)
        assert (
            D(data["virtual"][0]["qty"]) == data["actual"][0]["qty"] == 10
            and sql(c, "select count(*) from orders").scalar() == 1
        )


def test_experiment(db):
    with engine().begin() as c:
        t = now().replace(microsecond=0) - timedelta(hours=7)
        for i in range(24):
            candle(c, "BTCUSDT", "15m", t + timedelta(minutes=15 * i), dict(close="10", closed=True), True)
        data = dict(
            name="Case",
            assumption="Trend",
            baseline="Hold",
            success="Netto",
            abort="DD",
            dataset="Test",
            bot="b",
            capital=1000,
            variants=[{}, {"fast": 3}],
            max_runs=1,
            max_cost=0,
            seconds=10,
            scheduled=now(),
        )
        h = freeze(c, db, data, "owner")
        put(c, db, "hypotheses", "id", h)
        schedule_runs(c, db)
        j = claim(c, ["replay"])
        run = run_backtest(c, db, j)
        assert [x["status"] for x in run["body"]["variants"]] == ["DONE", "LIMIT"]
        assert run["body"]["inputs"]["author"] == "owner"
        assert len(run["body"]["bars"]) == 24 and not claim(c, ["replay"])


def test_decision_revocation(db):
    from app.modules.research.review import propose
    from app.modules.trading.planner import net
    from app.web.actions import action

    with engine().begin() as c:
        bot = doc(c, db, "bots", "b")
        put(c, db, "bots", "b", dict(bot["body"], profile="REVIEW"), "RUNNING", 1)
        article(c, db, dict(source="x", external="first", text="Published", license="LOCAL", official=True))
        key = one(c, "select id from docs where kind='events'")["id"]
        p = propose(
            c,
            db,
            dict(
                bot="b",
                side="BUY",
                quantity=1,
                price=10,
                expires=now() + timedelta(seconds=15),
                sources=[key],
                uncertainty="ungeprüft",
            ),
        )
        user = dict(role="owner", mfa_at=now())
        action(c, db, user, "approvals/" + p["id"] + "/decision", dict(approve=True, version=1), "POST")
        net(c, claim(c, ["risk"])["body"])
        oid = one(c, "select id from orders")["id"]
        article(c, db, dict(source="x", external="first", text="Correction", license="LOCAL"))
        assert not prepare(c, oid, 0)
        assert one(c, "select state from orders")["state"] == "VOID"
