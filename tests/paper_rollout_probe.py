"""Read-only probe fed to Python on stdin by test_paper_rollout. No actual threads or engines."""

import json
import os
import runpy
import sys
from contextlib import nullcontext
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch


def deny(*args, **kwargs):
    raise AssertionError("No DB, secret, network or worker access allowed")


def probe():
    if (os.getenv("COMPOSE_PROJECT_NAME"), os.getenv("ISOLATED"), os.getenv("OFFLINE")) != (
        "tpfix011sandbox",
        "1",
        "true",
    ):
        raise RuntimeError("sandbox only")

    from app.core import db

    db.engine = db.secret = deny
    from app.modules.operations.release import build_identity
    from app.web.routers import api
    from app.workers import tasks

    result = {
        "build": build_identity(),
        "revisions": sorted(p.name for p in Path("alembic/versions").glob("*.py")),
        "paper": sorted(p.name for p in Path("app/modules/research").glob("paper_*.py")),
    }

    class EndLoop(Exception):
        pass

    split = Path("app/core/partition.py").is_file()
    if split:
        from app.core.partition import release_key

        result["release"] = release_key()
    cases = [
        (role, scope)
        for role in ("gateway", "news", "scheduler")
        for scope in (("paper", "external") if split else ("legacy",))
    ]
    for role, scope in cases:
        os.environ["DB_ROLE"] = role
        os.environ["WORKER_SCOPE"] = scope
        workers, checks = [], []
        with patch("threading.Thread") as thread:
            if split:
                with patch.object(sys, "argv", ["app.partitioned", role, scope]):
                    runpy.run_module("app.partitioned", run_name="__main__")
            else:
                assert not Path("app/partitioned.py").exists()
                runpy.run_module("app.workers.runner", run_name="__main__")
            for call in thread.call_args_list:
                target, args = call.kwargs["target"], call.kwargs["args"]
                if target.__name__ == "partition_loop":
                    (checks if len(args) == 3 else workers).append(args)
                elif target.__name__ == "run":
                    workers.append(args)
                else:
                    assert target.__name__ == "connection_checks"
                    fake = dict(
                        engine=lambda mode: SimpleNamespace(connect=lambda: nullcontext(mode)),
                        work=lambda mode, r, checks_only: checks.append((r, mode, checks_only)),
                    )
                    with patch.dict(target.__globals__, fake), patch("time.sleep", side_effect=EndLoop):
                        try:
                            target(*args)
                        except EndLoop:
                            pass
        result[role + "/" + scope] = dict(workers=workers, checks=checks, tasks=tasks.TASKS.get(role, []))

    # Same request and untrusted header, different synthetic central selection.
    calls = []

    def engine(mode="PAPER"):
        calls.append(mode)
        return SimpleNamespace(begin=lambda: nullcontext(mode))

    api.engine = engine
    api.current = lambda request, c: {"role": "owner"}
    api.account = lambda c, lock: dict(id="fake", enabled=True, state="READY", sync=db.now())
    api.query = lambda c, *args: {"database": c}
    request = SimpleNamespace(url=SimpleNamespace(path="/api/v1/news"), headers={"X-Mode": "PAPER"})
    for mode in ("PAPER", "TESTNET", "LIVE"):
        api.control = lambda c: dict(mode=mode, generation=1)
        calls.clear()
        selected = json.loads(api.read(request).body)["database"]
        read = calls.copy()
        calls.clear()
        ready = api.ready()
        result[mode] = dict(selected=selected, read=read, ready=ready, health_calls=calls.copy())
    # An open stream consults central state again, even after the initial routing decision.
    selection = {"mode": "PAPER", "generation": 1}
    api.control = lambda c: selection.copy()
    api.sql = lambda *args: SimpleNamespace(scalar=lambda: 1)
    api.StreamingResponse = lambda iterator, **kwargs: iterator
    with patch("time.sleep", return_value=None):
        events = api.stream(request)
        first = json.loads(next(events).removeprefix("data: "))
        selection.update(mode="LIVE", generation=2)
        second = next(events)
        if split:
            assert second == "event: session-ended\ndata: {}\n\n"
            assert next(events, None) is None
            result["stream"] = [[first["mode"], first["generation"]], "ended"]
        else:
            second = json.loads(second.removeprefix("data: "))
            result["stream"] = [[entry["mode"], entry["generation"]] for entry in (first, second)]
        events.close()
    return result


if __name__ == "__main__":
    with patch("socket.socket.connect", deny), patch("socket.getaddrinfo", deny):
        print(json.dumps(probe()))
