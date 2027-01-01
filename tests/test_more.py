from decimal import Decimal as D

import pytest
from conftest import intent

from app.core.db import Problem, account, doc, docs, enc, engine, now, one, sql
from app.integrations.market import candle, history
from app.modules.operations.release import new_run
from app.modules.research.research import article
from app.modules.trading.book import book, pause, prepare, reserve, snapshot, update_order
from app.web.actions import action


def test_dataset_isolation(db):
    with engine().begin() as c:
        t = now()
        candle(c, "BTCUSDT", "15m", t, dict(close=10, closed=True), True)
        candle(c, "BTCUSDT", "15m", t, dict(close=11, closed=True), True)
        assert history(c, "BTCUSDT", "15m", t)[0]["revision"] == 2
        new_run(c, db, "reset")
        assert not history(c, "BTCUSDT", "15m", t) and not one(c, "select 1 from quotes_current")
        assert sql(c, "select count(*) from ticks").scalar() == 2


def test_audit(db):
    from scripts.audit import verify

    with engine().begin() as c:
        n = verify(c)["count"]
        assert n >= 5
        sql(c, "update events set actor='changed'")
        with pytest.raises(ValueError):
            verify(c)


def test_market_cluster(db):
    with engine().begin() as c:
        sql(c, "update accounts set policy=policy||cast(:p as jsonb)", p=enc(dict(cluster=150)))
        first = reserve(c, intent(db))
        second = reserve(c, intent(db, "two"))
        assert second["plan"]["decision"] == "REDUCE"
        assert first["reserved"] + second["reserved"] <= 150


def test_pagination(db):
    from app.integrations.broker import reconcile

    class Broker:
        mode = "TESTNET"

        def call(self, *args):
            return {"uid": "test"}

        def opened(self):
            return []

        def trades(self, s, i):
            yield dict(id=1, qty=1, price=10, commission=0, commissionAsset="USDT")
            raise TimeoutError

        def status(self, o):
            return dict(orderId=42, status="NEW", executedQty=1)

    with engine().begin() as c:
        prepare(c, reserve(c, intent(db))["id"], 0)
    with pytest.raises(TimeoutError), engine().begin() as c:
        reconcile(c, Broker())
    with engine().begin() as c:
        assert not sql(c, "select count(*) from fills").scalar() and account(c)["sync"] == db["sync"]


def test_lifecycle(db):
    with engine().begin() as c:
        user = dict(role="owner", mfa_at=now())

        def op(command):
            return action(c, db, user, "bots/b/actions", dict(action=command, name="Copy"), "POST")

        copy = op("clone")
        assert copy["state"] == "DRAFT" and not any(
            p["owner"] == copy["id"] for p in snapshot(c, db)["positions"]
        )
        assert op("pause")["state"] == "PAUSED"
        assert op("archive")["state"] == "ARCHIVED"
        with pytest.raises(Problem):
            op("start")


def test_risk_preview(db):
    with engine().begin() as c:
        user = dict(role="owner", mfa_at=now())
        reserve(c, intent(db))
        preview = action(c, db, user, "policy", dict(version=1, cap=10, preview=True), "POST")
        assert preview["available"] == 0 and snapshot(c, account(c))["available"] > 0


def test_alerts(db):
    from app.modules.trading.book import alert

    with engine().begin() as c:
        pause(c, db, "Fehler", True)
        alert(c, db, "Fehler")
        assert len(docs(c, db, "alerts")) == 1
        action(c, db, dict(role="operator"), "alerts/risk/ack", {}, "POST")
        assert doc(c, db, "alerts", "risk")["state"] == "ACK" and account(c)["hard"]


def test_runner_isolation(db):
    with engine().begin() as c:
        with pytest.raises(Exception):
            action(
                c,
                db,
                dict(role="operator"),
                "bots",
                dict(
                    name="unknown", strategy="os.system", group="safe", symbol="BTCUSDT", budget=1, stop=0.1
                ),
                "POST",
            )
        require_order = reserve(c, intent(db))
        assert require_order and not reserve(c, dict(intent(db, "x"), mode="LIVE"))


def test_live_guard(db):
    from app.modules.operations.release import switch

    switch("LIVE", 1, "owner", True)
    with engine("LIVE").begin() as c:
        with pytest.raises(Problem):
            action(
                c, account(c), dict(role="owner", mfa_at=now()), "safety/resume", dict(reason="test"), "POST"
            )
        assert not snapshot(c, account(c))["positions"]


def test_protection(db):
    from app.modules.trading.protection import protect

    with engine().begin() as c:
        db["policy"]["protection"] = "STOP_LOSS_LIMIT"
        sql(c, "update accounts set policy=:p", p=enc(db["policy"]))
        book(c, db, "initial", "BTC", D(10), "fill", "b")
        pause(c, db, "Pause")
        data = dict(bot="b", symbol="BTCUSDT")
        o = protect(c, db, data)
        assert o["plan"]["intent"]["type"] == "STOP_LOSS_LIMIT"
        assert not protect(c, db, data)
        assert not reserve(c, dict(intent(db, "s"), side="SELL"))


def test_zero_external(db):
    with engine().begin() as c:
        row = article(c, db, dict(text="Do not export", source="q", external="1"))
        assert row["body"]["text"] is None
        assert not sql(c, "select 1 from events where body::text like '%Do not export%'").scalar()


def test_unknown_gap(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        prepare(c, oid, 0)
        update_order(c, oid, "FILLED", [], 10)
        assert snapshot(c, db)["reserved"] > 0 and account(c)["hard"]
        update_order(c, oid, "FILLED", [dict(id=32, qty=10, price=10, asset="USDT", fee=0)], 10)
        assert snapshot(c, db)["reserved"] == 0 and account(c)["hard"]


def test_sync_gate(db):
    with engine().begin() as c:
        sql(c, "update accounts set sync=now()-interval '120 seconds'")
        assert not reserve(c, intent(db))
        assert (
            "Abgleich"
            in one(c, "select body from events where kind='risk.decision.recorded'")["body"]["reason"]
        )
