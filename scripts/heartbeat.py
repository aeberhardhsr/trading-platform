"""Run on a separate host with its own alarm transport."""

import os
import sys
import time

import httpx


def overdue(current, last):
    return current - last >= 120


def monitor(url, cert, alarm):
    last = time.monotonic()
    notified = False
    while True:
        try:
            httpx.get(url, timeout=4, verify=cert, trust_env=False).raise_for_status()
            last = time.monotonic()
            notified = False
        except httpx.HTTPError:
            if overdue(time.monotonic() + 14, last) and not notified:
                try:
                    alarm()
                    notified = True
                except httpx.HTTPError:
                    print("Alarmkanal gestört, erneuter Versuch im nächsten Intervall", flush=True)
                    if os.getenv("SECONDARY_WEBHOOK"):
                        try:
                            send("SECONDARY_WEBHOOK")
                            notified = True
                        except httpx.HTTPError:
                            print("Zweiter Alarmkanal gestört", flush=True)
        time.sleep(9)


def send(channel="ALARM_WEBHOOK"):
    httpx.post(
        os.environ[channel], json={"message": "Alpina nicht erreichbar"}, timeout=5, trust_env=False
    ).raise_for_status()


if __name__ == "__main__":
    monitor(sys.argv[1], sys.argv[2], send)
