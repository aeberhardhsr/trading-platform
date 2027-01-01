"""No Compose startup, traffic, credentials or role changes. Opt-in sandbox only."""

import asyncio
import json
import os
import subprocess
from contextlib import ExitStack, nullcontext
from types import SimpleNamespace

import httpx
import pytest
from test_paper_sandbox import PROJECT, A, session, transaction, verify
from test_paper_sandbox import pytestmark as pytestmark
from test_paper_sandbox import sandbox as sandbox

from app.core import db, partition
from app.core.db import Problem, job, one, sql
from app.main import app
from app.web import partition as web
from app.web.routers import api
from app.workers import tasks


@pytest.fixture(autouse=True)
def isolated(monkeypatch):
    verify()
    for key in ("PAPER_CARRYOVER", "PAPER_RELEASE", "WEB_SCOPE", "DB_ROLE", "WORKER_SCOPE"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(db, "secret", lambda *a: pytest.fail("credential read"))


def test_single_compose_no_backend_publish():
    cfg = json.loads(
        subprocess.check_output(
            [
                "docker",
                "compose",
                "-p",
                PROJECT,
                "-f",
                "docker-compose.yml",
                "-f",
                "docker-compose.override.yml",
                "config",
                "--format",
                "json",
            ],
            env=dict(
                os.environ,
                COMPOSE_DISABLE_ENV_FILE="1",
                APP_PORT="8000",
                PAPER_IMAGE="offline:stub",
                COMPOSE_ENV_FILES="",
            ),
            text=True,
        )
    )
    services = cfg["services"]
    assert cfg["name"] == PROJECT
    assert [name for name, s in services.items() if s.get("ports")] == ["web"]
    assert services["web"]["environment"]["WEB_SCOPE"] == "front"
    assert services["web"]["ports"][0]["published"] == "8000"
    backend = services["web-paper"]
    assert backend["environment"]["WEB_SCOPE"] == "paper"
    assert not backend["environment"]["PAPER_RELEASE"]
    assert backend["network_mode"] == "service:web"
    assert "app.partitioned:paper" in backend["command"]
    assert "app.partitioned:front" in services["web"]["command"]
    assert "127.0.0.1" in backend["command"] and "8001" in backend["command"]
    assert backend["image"] == "offline:stub"
    for role in partition.PARTITIONED:
        for suffix, scope in (("", "external"), ("-paper", "paper")):
            service = services[role + suffix]
            assert service["environment"]["WORKER_SCOPE"] == scope
            assert service["environment"]["DB_ROLE"] == role
            assert service["command"] == ["python", "-m", "app.partitioned", role, scope]
            assert (service["image"] == "offline:stub") == bool(suffix)


def test_scope_is_fail_closed_before_engine_or_secrets(monkeypatch):
    for role in partition.PARTITIONED:
        monkeypatch.setenv("DB_ROLE", role)
        for scope, forbidden in (
            ("", "PAPER"),
            ("all", "LIVE"),
            ("paper", "LIVE"),
            ("paper", "TESTNET"),
            ("external", "PAPER"),
        ):
            monkeypatch.setenv("WORKER_SCOPE", scope)
            with pytest.raises(Problem):
                db.engine(forbidden)
    monkeypatch.setenv("WEB_SCOPE", "paper")
    monkeypatch.setenv("DB_ROLE", "web")
    with pytest.raises(Problem):
        db.engine("TESTNET")


def test_exclusive_session_per_lane_and_lost_session(sandbox):
    with transaction(sandbox) as first:
        owner = partition.take_lane(first, "PAPER", "gateway")
        partition.check_lane(first, owner)
        with transaction(sandbox) as second:
            with pytest.raises(Problem):
                partition.take_lane(second, "PAPER", "gateway")
            partition.check_lane(second, partition.take_lane(second, "PAPER", "check-gateway"))
            with pytest.raises(Problem):
                partition.check_lane(second, owner)
    with transaction(sandbox) as successor:
        partition.check_lane(successor, partition.take_lane(successor, "PAPER", "gateway"))
        with pytest.raises(Problem):
            partition.check_lane(successor, owner)


def test_no_producer_claim_or_feed_when_closed(sandbox, monkeypatch):
    from app.modules.portfolio import report
    from app.workers.scheduler import schedule

    with transaction(sandbox, commit=True) as c:
        job(c, A, "model", {}, "old")
        monkeypatch.setenv("DB_ROLE", "web")
        for task in partition.TASKS:
            with pytest.raises(Problem):
                job(c, A, task, {})
        monkeypatch.setattr(report, "close_day", lambda *args: None)
        sql(
            c,
            """insert into docs(aid,kind,id,state,body)
                 values ('a','sources','synthetic','ACTIVE',jsonb_build_object('interval',60))""",
        )
        schedule(c, A, feeds=partition.admitted(c))
        assert partition.inventory(c) == {"outstanding": 1, "unresolved": 0}
    monkeypatch.setenv("DB_ROLE", "gateway")
    monkeypatch.setenv("WORKER_SCOPE", "paper")
    with session() as c:
        c.query("set search_path to " + sandbox)
        with c.begin():
            owner = partition.take_lane(c, "PAPER", "gateway")
        assert not tasks.work(c, "gateway", owner=owner)
        assert one(c, "select attempts from jobs")["attempts"] == 0
        with pytest.raises(Problem):
            tasks.work(c, "gateway")


def test_handover_and_version_fence(sandbox, monkeypatch):
    # Synthetic local sessions all run as the sandbox socket user. Substitute
    # only the expected user names, never set a role or change a grant.
    def local_identity(c, statement, **kwargs):
        if "role" in kwargs:
            kwargs["role"] = "postgres"
        return one(c, statement.replace("a.usename='web'", "a.usename='postgres'"), **kwargs)

    with ExitStack() as lanes, session() as controller:
        controller.query("set search_path to " + sandbox)
        controller.query("create temp table pulses (like public.pulses including indexes)")
        workers = {}
        with controller.begin():
            assert partition.schema_ready(controller)
            assert partition.missing_lanes(controller) == list(partition.LANES)
            for lane in partition.LANES:
                worker = lanes.enter_context(session())
                worker.query("set search_path to " + sandbox)
                with worker.begin():
                    owner = partition.take_lane(worker, "PAPER", lane)
                workers[lane] = worker, owner
                tasks.pulse(
                    controller, lane, dict(pid=owner[2], mode="PAPER", release=partition.release_key())
                )
        assert partition.missing_lanes(controller) == list(partition.LANES)
        monkeypatch.setattr(partition, "one", local_identity)
        with pytest.raises(Problem, match="Version"), controller.begin():
            partition.start_release(controller, "stale")
        with transaction(sandbox) as active:
            assert not partition.admitted(active)
            with pytest.raises(Problem, match="Transaktionen"), controller.begin():
                partition.start_release(controller, partition.release_key())
        with pytest.raises(Problem, match="Offene"), controller.begin():
            job(controller, A, "check-news", {})
            partition.start_release(controller, partition.release_key())
        with pytest.raises(Problem, match="Offene"), controller.begin():
            sql(controller, "insert into docs(aid,kind,id,state) values ('a','costs','old','RESERVED')")
            partition.start_release(controller, partition.release_key())
        with controller.begin():
            partition.start_release(controller, partition.release_key())
        with transaction(sandbox) as producer:
            assert partition.admitted(producer)
            monkeypatch.setenv("DB_ROLE", "web")
            job(producer, A, "model", {}, "allowed")
            with monkeypatch.context() as other:
                other.setattr(partition, "release_key", lambda: "ab" * 32)
                with pytest.raises(Problem):
                    job(producer, A, "model", {}, "stale")
        with transaction(sandbox, commit=True) as producer:
            job(producer, A, "check-gateway", {}, "mock")
        worker, owner = workers["check-gateway"]
        monkeypatch.setenv("DB_ROLE", "gateway")
        monkeypatch.setenv("WORKER_SCOPE", "paper")
        monkeypatch.setattr(tasks, "run_check", lambda c, a, j: {"mock": True})
        assert tasks.work(worker, "gateway", checks_only=True, owner=owner)
        assert one(worker, "select status, result from jobs") == {"status": "DONE", "result": {"mock": True}}
    with transaction(sandbox) as producer:
        assert not partition.admitted(producer)


def request(method, path, **kwargs):
    async def send():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://localhost"
        ) as client:
            return await client.request(method, path, **kwargs)

    return asyncio.run(send())


def test_front_trusts_control_only_and_never_falls_back(monkeypatch):
    monkeypatch.setenv("WEB_SCOPE", "front")
    ctl = dict(mode="PAPER", generation=7)
    monkeypatch.setattr(web, "destination", lambda request: (ctl.copy(), "fake"))
    sent = []

    def forward(req):
        sent.append(req)
        return httpx.Response(200, text="paper-only")

    backend = SimpleNamespace(
        URL=httpx.URL,
        HTTPError=httpx.HTTPError,
        AsyncClient=lambda **kw: httpx.AsyncClient(transport=httpx.MockTransport(forward), **kw),
    )
    monkeypatch.setattr(web, "httpx", backend)
    headers = {"X-Mode": "LIVE", "X-Route-Account": "forged", "X-Route-Generation": "4", "X-List-Only": "1"}
    for path in (
        "/settings?tab=models",
        "/news",
        "/research",
        "/backtesting",
        "/performance",
        "/api/v1/news",
        "/api/v1/paper-cloud",
    ):
        assert request("GET", path, headers=headers).text == "paper-only"
        assert str(sent[-1].url) == "http://127.0.0.1:8001" + path
        assert sent[-1].headers["x-route-account"] == "fake"
        assert sent[-1].headers["x-route-generation"] == "7"
        assert sent[-1].headers["x-list-only"] == "1"

    def offline(req):
        raise httpx.ConnectError("unavailable")

    backend.AsyncClient = lambda **kw: httpx.AsyncClient(transport=httpx.MockTransport(offline), **kw)
    assert request("POST", "/api/v1/models/x/test", json={}).status_code == 503
    ctl.update(mode="TESTNET", generation=8)
    observed = []

    def engine(mode="PAPER"):
        observed.append(mode)
        return SimpleNamespace(begin=lambda: nullcontext(mode))

    monkeypatch.setattr(api, "engine", engine)
    monkeypatch.setattr(api, "current", lambda *args: {"role": "owner"})
    monkeypatch.setattr(api, "control", lambda c: ctl.copy())
    monkeypatch.setattr(api, "account", lambda *args: A)
    monkeypatch.setattr(api, "query", lambda c, *args: {"mode": c})
    assert request("GET", "/api/v1/news", headers={"X-Mode": "PAPER"}).json() == {"mode": "TESTNET"}
    assert observed == ["PAPER", "TESTNET"]
    monkeypatch.setattr(api, "control", lambda c: dict(mode="PAPER", generation=9))
    assert request("GET", "/api/v1/news").status_code == 409


def test_backend_allowlist_generation_account_assets_and_csrf(monkeypatch):
    monkeypatch.setenv("WEB_SCOPE", "paper")
    ctl = dict(mode="PAPER", generation=12)
    monkeypatch.setattr(api, "engine", lambda *args: SimpleNamespace(begin=lambda: nullcontext("PAPER")))
    monkeypatch.setattr(api, "control", lambda c: ctl.copy())
    monkeypatch.setattr(api, "account", lambda *args: A)
    monkeypatch.setattr(api, "query", lambda c, *args: {"mode": c})
    monkeypatch.setattr(web, "one", lambda c, query, **kwargs: ctl.copy() if "control" in query else A)
    headers = {"X-Route-Account": "a", "X-Route-Generation": "12"}
    for path in (
        "/settings",
        "/settings?tab=mode",
        "/settings?tab=connections",
        "/orders",
        "/api/v1/stream",
        "/api/v1/users",
        "/api/v1/health/ready",
    ):
        assert request("GET", path, headers=headers).status_code == 404
    for path in (
        "settings/mode",
        "settings/pilot-approve",
        "settings/connections",
        "orders/x/cancel",
        "safety/resume",
        "policy",
        "bots",
        "demo",
        "paper-sessions",
        "auth/login",
    ):
        assert request("POST", "/api/v1/" + path, headers=headers, json={}).status_code == 404
    assert request("POST", "/api/v1/models/x/test", headers=headers, json={}).status_code == 409
    headers["X-Paper-Release"] = partition.release_key()
    asset = "/paper-assets/" + partition.release_key() + "/js/desk.js"
    assert "X-Paper-Release" in request("GET", asset).text
    assert request("GET", asset.replace(partition.release_key(), "0" * 64)).status_code == 409
    from app.auth import service

    monkeypatch.setattr(service, "one", lambda *args, **kwargs: {"role": "owner", "csrf": "synthetic"})
    assert request("POST", "/api/v1/models/x/test", headers=headers, json={}).status_code == 403
    assert request("GET", "/api/v1/news", headers=headers).json() == {"mode": "PAPER"}
    assert request("GET", "/api/v1/news", headers={**headers, "X-Route-Account": "old"}).status_code == 409
    ctl.update(generation=13)
    assert request("GET", "/api/v1/news", headers=headers).status_code == 409
    ctl.update(mode="LIVE", generation=12)
    assert request("GET", "/api/v1/news", headers=headers).status_code == 409


def test_only_exact_reviewed_failures_can_be_carried(sandbox, monkeypatch):
    from decimal import Decimal

    from app.modules.research.paper_budget import charge, charged_until

    with transaction(sandbox) as c:
        job(c, A, "model", {}, "mock")
        sql(c, "update jobs set status='FAILED', attempts=13")
        sql(
            c,
            """insert into docs(aid,id,kind,state,body)
                    select 'a','mock-'||i,'costs','RESERVED',jsonb_build_object(
                        'provider','OpenAI','task','Klassifikation','estimate','0.0030720')
                    from generate_series(1,13) i""",
        )
        cohort = partition.legacy_reservations(c)
        assert cohort["eligible"] and cohort["n"] == 13
        for invalid in ("", "0" * 64):
            monkeypatch.setenv("PAPER_CARRYOVER", invalid)
            with pytest.raises(Problem):
                partition.require_drained(c)
        monkeypatch.setenv("PAPER_CARRYOVER", cohort["fingerprint"])
        partition.require_drained(c)
        costs = db.allrows(c, "select * from docs")
        assert sum(charge(r) for r in costs) == Decimal("0.039936")
        future = db.now().replace(year=db.now().year + 1)
        assert all(charged_until(r, future) == future for r in costs)
        assert one(c, "select status, attempts from jobs") == {"status": "FAILED", "attempts": 13}
        for change in (
            "update docs set id='other' where id='mock-1'",
            "update docs set created=created-interval '1 second'",
            "update docs set state='DONE'",
            "update docs set body=body||jsonb_build_object('estimate','0.001')",
            "update jobs set status='PENDING'",
            "update jobs set status='DONE'",
            "insert into docs(aid,id,kind,state) values ('a','another','costs','RESERVED')",
        ):
            c.query("savepoint prior")
            c.query(change)
            with pytest.raises(Problem):
                partition.require_drained(c)
            c.query("rollback to prior")
