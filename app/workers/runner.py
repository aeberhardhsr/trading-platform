import os
import random
import threading
import time
from datetime import timedelta

from app.core import partition
from app.core.db import (
    MODES,
    account,
    engine,
    now,
    sql,
)
from app.integrations.broker import credentials, leader, reconcile, stream_event, tick
from app.integrations.market import public
from app.modules.trading.book import pause
from app.workers.scheduler import schedule
from app.workers.tasks import TASKS, pulse, work


def user_stream(mode, broker, epoch):
    def active():
        with engine(mode).begin() as connection:
            return account(connection, False)["sender"] == epoch

    while active():
        try:
            for data in broker.stream():
                with engine(mode).begin() as c:
                    if account(c)["sender"] != epoch:
                        return
                    stream_event(c, data)
        except Exception:
            with engine(mode).begin() as c:
                if account(c)["sender"] != epoch:
                    return
                pause(c, account(c), "Privater Stream unterbrochen", True)
            time.sleep(10)


def check_sync(c, mode, uptime):
    # On a cold start PAPER first rebuilds its virtual snapshot. Order checks
    # continue to reject stale snapshots during this first watchdog interval.
    if mode == "PAPER" and uptime < 10:
        return
    a = account(c)
    if a["enabled"] and (not a["sync"] or now() - a["sync"] >= timedelta(seconds=120)):
        pause(c, a, "Abgleich älter als 120 s", True)


def partition_loop(role, mode, checks_only=False):
    """One non-pooled session per job or probe lane. Never reuse a lost lock."""
    lane = "check-" + role if checks_only else role
    while True:
        try:
            with engine(mode).connect() as c:
                c.detach()
                with c.begin():
                    owner = partition.take_lane(c, mode, lane)
                last = None
                while True:
                    if last is None or time.monotonic() - last >= 10:
                        with c.begin():
                            partition.check_lane(c, owner)
                            a = account(c, False)
                            if not a or a["mode"] != mode:
                                raise RuntimeError("Falsches Konto")
                            ready = mode != "PAPER" or partition.admitted(c)
                            if role == "scheduler":
                                schedule(c, a, feeds=ready)
                            pulse(
                                c,
                                lane,
                                dict(
                                    status="bereit" if ready else "gesperrt",
                                    mode=mode,
                                    pid=owner[2],
                                    release=partition.release_key(),
                                    queue=sql(c, "select count(*) from jobs where status='PENDING'").scalar(),
                                ),
                            )
                        last = time.monotonic()
                    if role == "scheduler" or not work(c, role, checks_only=checks_only, owner=owner):
                        time.sleep(2 if checks_only else 1)
        except Exception as exc:
            print(lane, mode, type(exc).__name__, flush=True)
            time.sleep(4 + random.random())


def run(role, mode):
    if role in partition.PARTITIONED:
        raise RuntimeError("Getrennter Worker erforderlich")
    started = time.monotonic()
    while True:
        try:
            with engine(mode).connect() as c:
                if role == "execution":
                    c.detach()
                broker = None
                epoch = None
                if role == "execution":
                    with c.begin():
                        epoch = leader(c)
                        a = account(c)
                        if epoch is not None:
                            from app.modules.operations.release import restart

                            restart(c, a)
                        pilot = a["policy"].get("pilot")
                        if epoch is not None and mode != "PAPER" and a["policy"].get("fingerprint"):
                            broker = credentials(a)
                            from app.modules.operations.pilot import verify_connection

                            verify_connection(c, a, broker)
                            reconcile(c, broker)
                            threading.Thread(
                                target=user_stream, args=(mode, broker, epoch), daemon=True
                            ).start()
                    if epoch is None:
                        time.sleep(4)
                        continue
                last = 0.0
                while True:
                    if role == "execution":
                        if mode != "PAPER":
                            with c.begin():
                                setting = account(c, False)["policy"]
                                if broker and not setting.get("fingerprint"):
                                    break
                                if setting.get("fingerprint") and (
                                    not broker or setting.get("pilot") != pilot
                                ):
                                    break
                        tick(c, epoch, broker)
                    if time.monotonic() - last >= 10:
                        with c.begin():
                            a = account(c, False)
                            if role == "scheduler":
                                schedule(c, a)
                            if role == "watchdog":
                                check_sync(c, mode, time.monotonic() - started)
                            pulse(
                                c,
                                role,
                                dict(
                                    status="bereit"
                                    if mode == "PAPER" or broker or role != "execution"
                                    else "Nicht konfiguriert",
                                    queue=sql(c, "select count(*) from jobs where status='PENDING'").scalar(),
                                ),
                            )
                        last = time.monotonic()
                    if role == "market" and os.getenv("PUBLIC_FEEDS") == "1":
                        with c.begin():
                            market_account = account(c, False)
                        if mode == "PAPER" and market_account["policy"].get("public"):
                            public(mode, ["BTCUSDT", "ETHUSDT"])
                        elif market_account["policy"].get("symbol"):
                            options = (
                                {
                                    "base": "https://testnet.binance.vision/api/v3",
                                    "stream": "wss://stream.testnet.binance.vision/stream?streams=",
                                }
                                if mode == "TESTNET"
                                else {}
                            )
                            public(mode, [market_account["policy"]["symbol"]], **options)
                    busy = role in TASKS and work(c, role, broker)
                    if not busy:
                        time.sleep(1 if role in TASKS else 5)
        except Exception as e:
            print(role, mode, type(e).__name__, getattr(getattr(e, "orig", None), "sqlstate", ""))
            time.sleep(4 + random.random())


def connection_checks(role):
    if role in partition.PARTITIONED:
        raise RuntimeError("Getrennter Prüfdienst erforderlich")
    # A slow external read must never stall order submission or the watchdog.
    while True:
        for mode in MODES:
            try:
                with engine(mode).connect() as c:
                    work(c, role, checks_only=True)
            except Exception as exc:
                print("Verbindungstest", role, type(exc).__name__)
        time.sleep(2)


def start():
    role = os.environ["DB_ROLE"]
    selected = partition.modes(role)
    if role in ("watchdog", "execution"):
        threading.Thread(target=connection_checks, args=(role,), daemon=True).start()
    for mode in selected:
        if role in partition.PARTITIONED:
            threading.Thread(target=partition_loop, args=(role, mode)).start()
            if role != "scheduler":
                threading.Thread(target=partition_loop, args=(role, mode, True), daemon=True).start()
        else:
            threading.Thread(target=run, args=(role, mode)).start()


if __name__ == "__main__":
    start()
