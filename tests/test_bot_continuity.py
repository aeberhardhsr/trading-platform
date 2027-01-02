from datetime import timedelta

import pytest
from conftest import intent

from app.core.db import account, engine, now, one, put, sql
from app.integrations.broker import tick
from app.integrations.market import candle
from app.modules.operations.release import after_reconciliation, restart
from app.modules.trading.book import pause, pending, prepare, reserve, snapshot, update_order
from app.modules.trading.planner import cycle, net
from app.modules.trading.protection import confirmed, gaps, monitor
from app.workers.runner import check_sync
from app.workers.tasks import work


def buy(c, a, ref="buy", qty="10"):
    with c.begin():
        sql(c, "set local role risk")
        oid = reserve(c, intent(a, ref, qty))["id"]
        sql(c, "set local role execution")
        assert prepare(c, oid, 0)
        trade = dict(id=ref, qty=qty, price=10, fee=0, asset="USDT")
        update_order(c, oid, "FILLED", [trade], qty)
        assert account(c)["state"] == "RECOVERING"
        assert not account(c)["hard"]
    assert work(c, "risk")
    with c.begin():
        stop = one(c, "select * from orders where state='RESERVED'")
        assert not confirmed(snapshot(c, a))
        assert not reserve(c, intent(a, "too-early"))
        return stop["id"]


def cover(c, a, ref="buy", qty="10"):
    stop = buy(c, a, ref, qty)
    with c.begin():
        sql(c, "set local role execution")
        assert prepare(c, stop, 0)
        update_order(c, stop, "NEW", [], 0)
        assert account(c)["state"] == "READY"
        assert confirmed(snapshot(c, a))
    return stop


def stage(c, a, amount="-10"):
    with c.begin():
        data = dict(
            symbol="BTCUSDT",
            version=a["version"],
            versions={"b": 1},
            origin="cycle",
            until=now().timestamp() + 30,
            wants={"b": amount},
        )
        sql(c, "set local role portfolio")
        put(c, a, "targets", data["origin"], data)
        sql(c, "set local role risk")
        net(c, data)
        net(c, data)
        assert sum(o["reserved"] for o in pending(c, a)) == 10
        return one(c, "select * from orders where state='WAITING_STOP'")


class Exchange:
    mode = "TESTNET"

    def __init__(self, qty=10, uncertain=False):
        self.qty = qty
        self.uncertain = uncertain
        self.canceled = []
        self.sent = []

    def cancel(self, o, *, only_new):
        assert only_new
        self.canceled.append(o["id"])
        return dict(
            status="CANCELED",
            origClientOrderId=o["id"],
            symbol=o["symbol"],
            executedQty=1 if self.uncertain else 0,
        )

    def send(self, o):
        self.sent.append(o["id"])
        return dict(
            status="FILLED" if self.qty == 10 else "EXPIRED",
            executedQty=self.qty,
            fills=[dict(tradeId=234, qty=self.qty, price="10", commission=0, commissionAsset="USDT")],
        )


@pytest.mark.parametrize("qty", [10, 6])
def test_protected_exit(db, qty):
    with engine().connect() as c:
        stops = [cover(c, db, "first", "3"), cover(c, db, "second", "7")]
        # A falling trend must exit the actual balance, including both protected fills.
        with c.begin():
            end = now()
            for n in range(20):
                stamp = end - timedelta(minutes=15 * (20 - n))
                candle(c, "BTCUSDT", "15m", stamp, dict(close=str(12 - n / 10), closed=True), True)
            cycle(c, dict(symbol="BTCUSDT", frame="15m", stamp=stamp.isoformat()))
        assert work(c, "risk")
        with c.begin():
            exit_order = one(c, "select * from orders where state='WAITING_STOP'")
            assert sum(o["reserved"] for o in pending(c, db)) == 10
        assert not exit_order["reserved"] and exit_order["plan"]["time_in_force"] == "IOC"
        ex = Exchange(qty)
        with c.begin():
            sql(c, "set role execution")
        try:
            tick(c, 0, ex)
        finally:
            with c.begin():
                sql(c, "reset role")
        assert ex.canceled == stops and ex.sent == [exit_order["id"]]
        with c.begin():
            if qty == 10:
                assert not gaps(snapshot(c, db)) and account(c)["state"] == "READY"
                assert not pending(c, db)
                return
            assert account(c)["state"] == "RECOVERING"
        assert work(c, "risk")
        with c.begin():
            assert pending(c, db)[0]["qty"] == 4


@pytest.mark.parametrize("case", ["pause", "uncertain", "partial", "interrupted", "changed", "filled"])
def test_no_unsafe_replacement(db, case):
    with engine().connect() as c:
        stop = cover(c, db)
        order = stage(c, db, "-3" if case == "partial" else "-10")
        ex = Exchange(uncertain=case == "uncertain")
        with c.begin():
            if case == "pause":
                pause(c, account(c), "Manuell")
            elif case == "partial":
                assert not order
            elif case == "interrupted":
                sql(c, "update orders set state='RELEASING' where id=:i", i=order["id"])
            elif case == "changed":
                sql(c, "update docs set version=version+1 where kind='bots'")
            elif case == "filled":
                update_order(
                    c, stop, "PARTIALLY_FILLED", [dict(id=21, qty=2, price=9, fee=0, asset="USDT")], 2
                )
        tick(c, 0, ex)
        assert not ex.sent
        with c.begin():
            assert not one(c, "select 1 from orders where state in ('RELEASING','WAITING_STOP')")
            assert ex.canceled == ([stop] if case == "uncertain" else [])
            if case in ("uncertain", "interrupted"):
                assert account(c)["hard"] and not account(c)["sync"]
            else:
                assert pending(c, db)[0]["id"] == stop


@pytest.mark.parametrize("case", ["manual", "late", "watchdog", "rejected", "restart"])
def test_cover_cannot_lift_other_blocks(db, case):
    with engine().connect() as c:
        stop = buy(c, db)
        with c.begin():
            if case == "manual":
                pause(c, account(c), "Manuell")
            elif case in ("late", "watchdog"):
                sql(c, "update accounts set since=now()-interval '31 seconds'")
                if case == "watchdog":
                    sql(c, "set local role watchdog")
                    check_sync(c)
                    sql(c, "set local role execution")
                else:
                    monitor(c, account(c))
                assert account(c)["hard"]
            elif case == "restart":
                assert not restart(c, account(c))
            update_order(c, stop, "REJECTED" if case == "rejected" else "NEW", [], 0)
            assert account(c)["state"] == ("PAUSED" if case == "manual" else "BLOCKED")


@pytest.mark.parametrize("case", ["ready", "manual", "hard", "stale", "other"])
def test_restart_restores_only_ready_testnet(db, case):
    with engine().begin() as c:
        if case in ("hard", "manual"):
            pause(c, account(c), "Stopp", case == "hard")
        previous = restart(c, account(c))
        if case == "stale":
            sql(c, "update accounts set sync=null")
        after_reconciliation(c, previous if case != "other" else "another")
        assert account(c)["state"] == (
            "READY" if case == "ready" else "BLOCKED" if case == "hard" else "PAUSED"
        )
