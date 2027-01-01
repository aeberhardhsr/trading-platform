from app.core.db import account, allrows, engine
from app.integrations.broker import import_deposits
from app.modules.operations.release import restart
from app.modules.trading.book import pause, snapshot


def test_deposits(db):
    with engine().begin() as c:
        pause(c, db, "Sperre", True)
        rows = [dict(id="a", coin="USDT", walletType=0, status=1, amount="5000")] * 2
        assert not import_deposits(c, db, 16000, rows) and snapshot(c, db)["equity"] == 10000
        for _ in range(2):
            assert import_deposits(c, db, 15000, rows)
        assert snapshot(c, db)["net"] == 0 and snapshot(c, db)["budget"] == 8000 and account(c)["hard"]


def test_recovery(db):
    with engine().begin() as c:
        pause(c, db, "Sperre", True)
    engine().dispose()
    with engine().begin() as c:
        restart(c, account(c))
        assert account(c)["state"] == "BLOCKED" and account(c)["reason"] == "Sperre"
        assert [
            r["body"]["after"]
            for r in allrows(c, "select body from events where kind='account.state' order by seq")
        ][-3:] == ["STARTING", "SYNCING", "BLOCKED"]
