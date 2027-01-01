"""Local readiness inspection for the separated PAPER web container."""

import json
import os

from app.core.db import account, engine, now, one, require, sql
from app.core.partition import admitted, inventory, missing_lanes, release_key, schema_ready


def status(c):
    a = account(c, False)
    selected = one(c, "select mode,generation from control")
    return dict(
        release=release_key(),
        schema=schema_ready(c),
        missing=missing_lanes(c),
        admission=admitted(c),
        selected=selected,
        synced=bool(
            a
            and a["mode"] == "PAPER"
            and a["enabled"]
            and a["state"] == "READY"
            and a["sync"]
            and 0 <= (now() - a["sync"]).total_seconds() < 120
        ),
        **inventory(c),
    )


if __name__ == "__main__":
    require(
        os.environ.get("WEB_SCOPE") == "paper" and os.environ.get("DB_ROLE") == "web",
        "Nur im PAPER-Webdienst",
        503,
    )
    with engine().begin() as connection:
        sql(connection, "set transaction read only")
        result = status(connection)
    print(json.dumps(result))
    if (
        not result["schema"]
        or result["missing"]
        or not result["admission"]
        or not result["synced"]
        or result["selected"]["mode"] != "PAPER"
    ):
        raise SystemExit(1)
