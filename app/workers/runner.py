import os
import random
import threading
import time
from datetime import timedelta

from app.core.db import (
    MODES,
    account,
    engine,
    now,
    sql,
)
from app.integrations.broker import credentials, leader, reconcile, stream_event, tick
from app.integrations.market import needs_second_cycles, public
from app.modules.trading.book import pause
from app.modules.trading.protection import check_cover_timeout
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


def check_sync(c):
    a = account(c)
    check_cover_timeout(c, a)
    if a["enabled"] and (not a["sync"] or now() - a["sync"] >= timedelta(seconds=120)):
        pause(c, a, "Abgleich älter als 120 s", True)


def run(role, mode):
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
                            from app.modules.operations.release import after_reconciliation, restart

                            previously_ready = restart(c, a)
                        if epoch is not None and a["policy"].get("fingerprint"):
                            broker = credentials(a)
                            from app.integrations.broker import verify_connection

                            verify_connection(c, a, broker)
                            if reconcile(c, broker) and previously_ready:
                                after_reconciliation(c, previously_ready)
                            threading.Thread(
                                target=user_stream, args=(mode, broker, epoch), daemon=True
                            ).start()
                    if epoch is None:
                        time.sleep(4)
                        continue
                last = 0.0
                idle = 1.0 if role in TASKS else 5.0
                while True:
                    if role == "execution":
                        with c.begin():
                            current = account(c, False)
                            if current["sender"] != epoch or bool(
                                current["policy"].get("fingerprint")
                            ) != bool(broker):
                                break
                        tick(c, epoch, broker)
                    if time.monotonic() - last >= 10:
                        with c.begin():
                            a = account(c, False)
                            if role in ("portfolio", "risk", "execution"):
                                # Each stage must wake up before a one-second signal expires.
                                fast = a["enabled"] and needs_second_cycles(c, a)
                                idle = 0.1 if fast else 1.0
                            if role == "scheduler":
                                schedule(c, a)
                            if role == "watchdog":
                                check_sync(c)
                            pulse(
                                c,
                                role,
                                dict(
                                    status="bereit"
                                    if broker or role != "execution"
                                    else "Nicht konfiguriert",
                                    queue=sql(c, "select count(*) from jobs where status='PENDING'").scalar(),
                                ),
                            )
                        last = time.monotonic()
                    if role == "market" and os.getenv("PUBLIC_FEEDS") == "1":
                        with c.begin():
                            from app.integrations.market import subscriptions

                            symbols = subscriptions(c)
                        if symbols:
                            options = (
                                {
                                    "base": "https://testnet.binance.vision/api/v3",
                                    "stream": "wss://stream.testnet.binance.vision/stream?streams=",
                                }
                                if mode == "TESTNET"
                                else {}
                            )
                            public(mode, symbols, **options)
                    busy = role in TASKS and work(c, role, broker)
                    if not busy:
                        time.sleep(idle)
        except Exception as e:
            print(role, mode, type(e).__name__, getattr(getattr(e, "orig", None), "sqlstate", ""))
            time.sleep(4 + random.random())


def connection_checks(role):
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
    if role in ("watchdog", "execution", "gateway", "news"):
        threading.Thread(target=connection_checks, args=(role,), daemon=True).start()
    for mode in MODES:
        threading.Thread(target=run, args=(role, mode)).start()


if __name__ == "__main__":
    start()
