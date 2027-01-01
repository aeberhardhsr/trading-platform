"""Reference workload and shorter diagnostic. Requires isolated QA database."""

import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from decimal import Decimal as D

from fastapi.testclient import TestClient

from app.core.db import account, claim, digest, enc, engine, finish, now, one, put, sql, uid
from app.core.domain import Bot
from app.integrations.market import candle, quote
from app.main import app
from app.modules.operations.release import new_run
from app.modules.trading.book import book, pause, snapshot, state
from app.modules.trading.planner import cycle, net


def measure(mode):
    assert os.environ["ISOLATED"] == "1" and os.environ["DB_ROLE"] == "postgres"
    short = mode in ("preflight", "benchmark")
    soak = mode == "test-soak"
    warm = 0 if short or soak else 600
    duration = 100 if mode == "benchmark" else 20 if short else 72 * 3600 if soak else 3600
    count = 10000 if mode == "preflight" else 1000000
    symbols = ["T" + str(i).zfill(2) + "USDT" for i in range(20)]
    sessions = []
    with engine().begin() as c:
        sql(c, "update jobs set status='CANCELED' where status in ('PENDING','WORKING')")
        sql(c, "truncate ticks")
        a = new_run(c, account(c), "Referenzlast")
        from tests.conftest import defaults

        defaults(c, a)
        a = one(c, "update accounts set state='READY',sync=now(),enabled=true where current_run returning *")
        book(c, a, "start", "USDT", D(10000), "flow")
        sql(
            c,
            "update docs set body=jsonb_set(body,'{symbols}',cast(:s as jsonb)) where aid=:a and kind='risk-groups'",
            s=enc(symbols),
            a=a["id"],
        )
        sql(
            c,
            """insert into ledger(aid,ref,asset,owner,counterparty,amount,kind,created)
  select :a, 'load'||i,'USDT','cash','external',case when i%2=0 then 1 else -1 end,'flow',now()-interval '1 second'*i from generate_series(1,:n) i""",
            a=a["id"],
            n=count,
        )
        sql(c, "analyze ledger")
        for i in range(50):
            bot = Bot(
                name="Load" + str(i),
                symbol=symbols[i % 20],
                strategy="trend",
                group="safe",
                budget=D(100),
                stop=D(".05"),
                frame="15m" if i % 40 < 20 else "1h",
            )
            put(c, a, "bots", str(i), bot.model_dump(), "RUNNING")
        for i in range(25):
            put(
                c,
                a,
                "sources",
                str(i),
                dict(name="Source" + str(i), type="JSON", category="Krypto", url="https://example.invalid"),
            )
        for i in range(5):
            name = uid()
            sql(c, "insert into users(name,role,password,mfa) values(:n,'reader','!','!')", n=name)
            token = uid()
            sql(
                c,
                "insert into sessions(token,name,expires) values(:t,:n,now()+interval '80 hours')",
                t=digest(token),
                n=name,
            )
            client = TestClient(app, base_url="https://testserver")
            client.cookies.set("session", token)
            sessions.append(client)
        base_stamp = now()
        for symbol in symbols:
            for f in ("15m", "1h"):
                for i in range(20):
                    candle(
                        c,
                        symbol,
                        f,
                        base_stamp - timedelta(minutes=(20 - i) * (15 if f == "15m" else 60)),
                        dict(close="10", closed=True),
                        True,
                    )
    print(
        json.dumps(
            dict(
                start=now().isoformat(),
                seconds=duration,
                warmup=warm,
                ledger=count,
                markets=20,
                frames=2,
                bots=50,
                sources=25,
                sessions=5,
                external_ms=None,
            )
        ),
        flush=True,
    )
    start = time.monotonic() + warm
    stop = start + duration
    results = {key: [] for key in ["dashboard", "ledger", "signal", "pause"]}

    def record(key, t):
        if time.monotonic() >= start:
            results[key].append((time.monotonic() - t) * 1000)

    def read(client):
        while time.monotonic() < stop:
            for route in ["dashboard", "ledger"]:
                t = time.monotonic()
                r = client.get("/api/v1/" + route)
                r.raise_for_status()
                record(route, t)
            time.sleep(0.3 if short else 5)

    def signals():
        round_no = 0
        while time.monotonic() < stop:
            t = time.monotonic()
            for i in range(25):
                with engine().begin() as c:
                    from app.modules.research.research import article

                    article(
                        c, a, dict(source=str(i), text="Meldung " + str(round_no), external=str(round_no))
                    )
            with engine().begin() as c:
                sql(c, "update accounts set sync=now() where current_run")
                for symbol in symbols:
                    quote(
                        c,
                        symbol,
                        dict(
                            bid="10",
                            ask="10",
                            liquidity=100,
                            status="TRADING",
                            revision="1",
                            types=["LIMIT"],
                            tick=".01",
                            step=".001",
                            minQty=".001",
                            minimum="1",
                            maxQty="1000",
                        ),
                    )
            t0 = time.monotonic()
            for symbol in symbols:
                for f in ["15m", "1h"]:
                    with engine().begin() as c:
                        last = one(
                            c, "select max(stamp) as t from ticks where symbol=:s and frame=:f", s=symbol, f=f
                        )
                        stamp = last["t"] + timedelta(minutes=15 if f == "15m" else 60)
                        candle(
                            c,
                            symbol,
                            f,
                            stamp,
                            dict(close="10.1" if round_no % 2 == 0 else "9.9", closed=True),
                        )
                        q = claim(c, ["cycle"])
                        if q and q["aid"] == a["id"]:
                            cycle(c, q["body"])
                            finish(c, q, "OK")
                            decision = claim(c, ["risk"])
                            if decision:
                                net(c, decision["body"])
                                finish(c, decision, "OK")
                                record("signal", t0)
            t1 = time.monotonic()
            with engine().begin() as c:
                pause(c, account(c), "Messung")
            record("pause", t1)
            with engine().begin() as c:
                assert account(c)["state"] == "PAUSED" and not snapshot(c, a)["orders"]
                state(c, account(c), "READY", "Messung")
                assert snapshot(c, a)["cash"] == 10000
            round_no += 1
            print(
                json.dumps(
                    dict(
                        round=round_no,
                        elapsed=time.monotonic() - start,
                        counts={k: len(v) for k, v in results.items()},
                    )
                ),
                flush=True,
            )
            if soak:
                engine().dispose()
            time.sleep(max(0, min(stop - time.monotonic(), (1.4 if short else 30) - (time.monotonic() - t))))

    with ThreadPoolExecutor(6) as pool:
        futures = [pool.submit(read, client) for client in sessions] + [pool.submit(signals)]
        for future in futures:
            future.result()
    report = {
        k: {
            "count": len(v),
            "p95_ms": sorted(v)[int(0.95 * (len(v) - 1))] if v else None,
            "max_ms": max(v, default=None),
        }
        for k, v in results.items()
    }
    print(json.dumps(report), flush=True)
    if not short:
        for key, limit in dict(dashboard=750, ledger=750, signal=2000).items():
            assert report[key]["count"] >= 1000 and report[key]["p95_ms"] <= limit
        assert report["pause"]["max_ms"] <= 1000


if __name__ == "__main__":
    measure(sys.argv[1])
