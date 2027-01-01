"""Explicit Compose entrypoints. Pre-split images must fail before starting a consumer."""

import os
import sys

from app.core.db import require
from app.core.partition import PARTITIONED


def _web(scope):
    require(os.getenv("DB_ROLE") == "web" and os.getenv("WEB_SCOPE") == scope, "Falscher Webbereich", 503)
    from app.main import app

    return app


def front():
    return _web("front")


def paper():
    return _web("paper")


if __name__ == "__main__":
    from app.workers.runner import start

    role, scope = sys.argv[1:]
    require(
        role in PARTITIONED and role == os.getenv("DB_ROLE") and scope == os.getenv("WORKER_SCOPE"),
        "Worker und Betriebsbereich stimmen nicht überein",
        503,
    )
    start()
