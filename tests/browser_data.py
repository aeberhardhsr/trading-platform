"""Populate only the isolated browser database with deterministic exchange records."""

import os

from app.core.db import account, engine, event, put, sql
from app.modules.operations.release import new_run
from app.modules.trading.book import pause, prepare, reserve, update_order
from tests.conftest import intent, setup


def seed():
    assert os.environ["ISOLATED"] == "1" and os.environ["DB_ROLE"] == "postgres"
    with engine().begin() as c:
        sql(c, "update control set mode='TESTNET',generation=generation+1")
        new_run(c, account(c), "Browser")
        sql(c, "update accounts set state='READY',enabled=true,sync=now() where current_run")
        a = setup(c)
        for i in range(2):
            put(c, a, "news", str(i), dict(name="Artikel " + str(i)))
            put(
                c,
                a,
                "model-runs",
                str(i),
                dict(
                    profile=dict(body=dict(name="Marktbericht", model="Beispiel")),
                    test=bool(i),
                    task="Bericht",
                    result=dict(summary="Auswertung " + str(i), sources=["Artikel " + str(i)]),
                    validation="VALID",
                    tokens=123,
                    seconds=0.52,
                ),
            )
        event(
            c,
            a,
            "reconciliation.failed",
            dict(gaps=[dict(asset="USDT", expected=100, actual=99, tolerance=0)]),
        )
        event(c, a, "signal.created", dict(bot="b", reason="BUY"))
        oid = reserve(c, intent(a))["id"]
        prepare(c, oid, a["sender"])
        update_order(c, oid, "PARTIAL", [dict(id=1, qty=4, price=10, asset="USDT", fee=0)], 4)
        # The simulated account discrepancy must persist through Not-Aus.
        pause(c, account(c), "Kontodifferenz", True)
        sql(c, "update accounts set policy=policy-'fingerprint' where current_run")
        for i, value in enumerate([9876, 10200, 9970, 10140]):
            event(
                c,
                a,
                "performance.changed",
                dict(after=dict(equity=value, net=value - 10000)),
                ref="sample" + str(i),
            )
            sql(
                c,
                "update events set created=now()-interval '1 hour' * :hours where aid=:a and ref=:r",
                hours=4 - i,
                a=a["id"],
                r="sample" + str(i),
            )


if __name__ == "__main__":
    seed()
