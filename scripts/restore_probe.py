"""Only in an isolated, newly restored test cluster."""

import os

from app.core.db import account, engine, one, sql
from app.integrations.broker import reconcile
from app.modules.trading.book import positions, prepare


class History:
    mode = "TESTNET"

    def call(self, *args):
        return {"uid": "restored"}

    def opened(self):
        return []

    def status(self, o):
        assert o["id"] == "restore-probe"
        return dict(status="FILLED", orderId=11, executedQty="1")

    def trades(self, s, i):
        assert s == "BTCUSDT" and i == 11
        return [dict(id=812, price="10", qty="1", commission="0", commissionAsset="USDT")]

    def balances(self):
        return [dict(asset="USDT", free="90", locked="0"), dict(asset="BTC", free="1", locked="0")]


def probe():
    assert os.environ["ISOLATED"] == "1"
    with engine().begin() as c:
        a = account(c)
        assert a["id"] == "testnet-restore-probe" and a["hard"] and not a["enabled"]
        assert not prepare(c, "restore-probe", a["sender"])
        assert reconcile(c, History())
        assert reconcile(c, History())
        assert sql(c, "select count(*) from fills where oid='restore-probe'").scalar() == 1
        assert one(c, "select state from orders where id='restore-probe'")["state"] == "FINAL"
        assert account(c)["hard"] and not account(c)["enabled"]
        assert sum(p["qty"] for p in positions(c, a) if p["asset"] == "BTC") == 1


if __name__ == "__main__":
    probe()
