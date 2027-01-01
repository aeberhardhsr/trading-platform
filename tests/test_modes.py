from datetime import timedelta

import pytest
from pydantic import ValidationError

from app.core.db import Problem, account, doc, engine, now, sql
from app.modules.operations.pilot import approve, stage
from app.modules.operations.release import switch
from app.modules.trading.book import snapshot


def profile(db):
    with engine().begin() as c:
        bot = dict(doc(c, db, "bots", "b")["body"], group="pilot")
        group = dict(doc(c, db, "risk-groups", "safe")["body"], symbols=["BTCUSDT"], strategies=["trend"])
    t = now()
    criteria = dict(
        registered=t - timedelta(days=62),
        started=t - timedelta(days=61),
        ended=t - timedelta(days=1),
        min_days=30,
        min_decisions=100,
        decisions=150,
        max_loss=100,
        observed_loss=25,
        stressed_net=20,
        benchmark=10,
        phases=["Trend", "Seitwärts"],
    )
    return dict(
        db["policy"],
        account="live-01",
        mode="LIVE",
        uid="synthetic",
        bot=bot,
        group=group,
        symbol=bot["symbol"],
        expires=t + timedelta(hours=1),
        tolerance={},
        initial_usdt=0,
        fingerprint="0" * 64,
        rights="simulation",
        operations="simulation",
        abort="simulation",
        reason="simulation",
        protection="STOP_LOSS_LIMIT",
        criteria=criteria,
        testnet="local",
        history="local",
        paper="local",
    )


def test_mode_switch(db):
    owner = dict(name="test")
    proposal = stage(owner, profile(db))
    approve(owner, proposal)
    with pytest.raises(Problem, match="Kontenabgleich"):
        switch("LIVE", 1, "test", True)
    with engine("LIVE").begin() as c:
        sql(c, "update accounts set sync=now()")
    with pytest.raises(Problem, match="MFA"):
        switch("LIVE", 1, "test", False)
    assert switch("LIVE", 1, "test", True)["generation"] == 2
    with engine("LIVE").begin() as c:
        assert account(c)["enabled"] and not snapshot(c, account(c))["positions"]
    with engine().begin() as c:
        assert not account(c)["enabled"] and snapshot(c, account(c))["equity"] == 10000
    with pytest.raises(Problem):
        switch("PAPER", 1, "test", True)
    assert switch("PAPER", 2, "test", False)["mode"] == "PAPER"
    with engine().begin() as c:
        assert (
            account(c)["enabled"]
            and account(c)["state"] == "READY"
            and snapshot(c, account(c))["equity"] == 10000
        )
    assert switch("LIVE", 3, "test", True)["mode"] == "LIVE"
    assert switch("PAPER", 4, "test", True)["mode"] == "PAPER"


def test_build_change(db, monkeypatch):
    user = dict(name="test")
    proposal = stage(user, profile(db))
    stale = stage(user, profile(db))
    approve(user, proposal)
    with pytest.raises(Problem, match="Vorschau erneuern"):
        approve(user, stale)
    with engine("LIVE").begin() as c:
        sql(c, "update accounts set sync=now()")
    monkeypatch.setattr("app.modules.operations.release.build_identity", lambda: "unknown")
    with pytest.raises(Problem, match="Softwarestand"):
        switch("LIVE", 1, "test", True)
    with engine().begin() as c:
        assert account(c)["enabled"]


def test_pilot_limits(db):
    p = profile(db)
    for key in p:
        with pytest.raises((Problem, ValidationError)):
            stage({"name": "test"}, {k: v for k, v in p.items() if k != key})
    for change in [
        dict(group=dict(p["group"], symbols=["BTCUSDT", "ETHUSDT"])),
        dict(symbol="ETHUSDT"),
        dict(cap=0),
        dict(expires=now() - timedelta(days=1)),
        dict(criteria=dict(p["criteria"], decisions=5)),
    ]:
        with pytest.raises((Problem, ValidationError)):
            stage({"name": "test"}, dict(p, **change))
