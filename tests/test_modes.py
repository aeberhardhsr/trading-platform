import pytest

from app.core.db import MODES, Problem, account, engine
from app.modules.operations.release import switch
from app.modules.trading.book import snapshot


def test_mode_switch(db):
    assert MODES == ("TESTNET", "LIVE")
    with pytest.raises(Problem):
        switch("UNKNOWN", 1, "owner", True)
    assert switch("LIVE", 1, "owner", True)["generation"] == 2
    with pytest.raises(Problem, match="veraltet"):
        switch("TESTNET", 1, "owner", True)
    with engine("LIVE").begin() as c:
        assert not account(c)["enabled"] and not snapshot(c, account(c))["positions"]
    assert switch("TESTNET", 2, "owner", True)["mode"] == "TESTNET"
    with engine().begin() as c:
        assert not account(c)["enabled"] and snapshot(c, account(c))["equity"] == 10000


def test_access_and_resume(db):
    from app.core.db import now, sql
    from app.integrations.broker import reconcile, verify_connection
    from app.web.actions import action

    class Exchange:
        mode = "TESTNET"

        def call(self, *args):
            return dict(uid=123, canTrade=True, accountType="SPOT", balances=self.balances())

        def balances(self):
            return [dict(asset="USDT", free=500, locked=0), dict(asset="BTC", free=1, locked=0)]

        def opened(self):
            return []

    with engine().begin() as c:
        from app.modules.operations.release import new_run

        new_run(c, account(c), "Reset")
        sql(c, """update accounts set policy=policy||'{"fingerprint":"key"}' where current_run""")
        a = account(c)
        for _ in range(2):
            verify_connection(c, a, Exchange())
            assert reconcile(c, Exchange())
        assert snapshot(c, a)["equity"] == 500
        user = dict(role="owner", mfa_at=now())
        with pytest.raises(Problem, match="Kontolimiten"):
            action(c, account(c), user, "safety/resume", dict(reason="test"), "POST")
        action(
            c,
            account(c),
            user,
            "policy",
            dict(version=a["version"], cap=100, loss=5, drawdown=".1", asset=50, cluster=100),
            "POST",
        )
        action(c, account(c), user, "safety/resume", dict(reason="test"), "POST")
        assert account(c)["enabled"] and account(c)["state"] == "READY"


def test_multi_bot_protection(db):
    from app.core.db import allrows, dec, doc, put, sql
    from app.modules.trading.book import book
    from app.modules.trading.protection import monitor

    with engine().begin() as c:
        b = doc(c, db, "bots", "b")
        put(c, db, "bots", "second", dict(b["body"], name="Second", symbol="ETHUSDT"))
        for owner, symbol in [("b", "BTC"), ("second", "ETH")]:
            book(c, db, owner, symbol, dec(1), "fill", owner)
        sql(c, "set local role risk")
        for _ in range(2):
            monitor(c, db)
        tasks = allrows(c, "select body from jobs where task='protect'")
        assert len(tasks) == 2 and {r["body"]["symbol"] for r in tasks} == {"BTCUSDT", "ETHUSDT"}
        assert account(c)["hard"]
