import time
from datetime import datetime, timedelta

from app.core.db import (
    doc,
    docs,
    job,
    now,
    put,
)


def schedule(c, a, *, feeds=True):
    from app.modules.research.lab import schedule_runs

    schedule_runs(c, a)
    for source in docs(c, a, "sources") if feeds else ():
        if source["state"] != "ACTIVE":
            continue
        r = doc(c, a, "fetch", source["id"])
        if not r or datetime.fromisoformat(r["body"]["next"]) <= now():
            job(
                c,
                a,
                "feed",
                {"id": source["id"]},
                source["id"] + "-" + str(int(time.time() / source["body"]["interval"])),
            )
    for cluster in docs(c, a, "events"):
        if (
            cluster["state"] in ("CONFIRMED", "UNCONFIRMED", "DISPUTED")
            and datetime.fromisoformat(cluster["body"]["expires"]) <= now()
        ):
            put(
                c,
                a,
                "events",
                cluster["id"],
                dict(cluster["body"], reason="Gültigkeit abgelaufen"),
                "EXPIRED",
                cluster["version"],
            )
    for alarm in docs(c, a, "alerts"):
        if alarm["state"] == "OPEN" and now() - alarm["created"] > timedelta(minutes=5):
            job(
                c,
                a,
                "notify",
                dict(key=alarm["id"], level=alarm["body"]["level"]),
                "alert-" + a["id"] + alarm["id"] + str(int(time.time() / 300)),
            )
    yesterday = str(now().date() - timedelta(days=1))
    from app.modules.portfolio.report import close_day

    close_day(c, a, yesterday)
