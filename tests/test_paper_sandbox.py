"""Opt-in PostgreSQL tests, exclusively through tpfix011sandbox's local psql socket.

No app engine, credentials, shared db fixture, bootstrap, persistent role changes or live requests.
"""

import json
import os
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import datetime
from decimal import Decimal as D
from uuid import uuid4

import httpx
import pytest
from psycopg.sql import Literal
from sqlalchemy.dialects import postgresql

from app.core.db import Problem, doc, docs, enc, one, put, sql
from app.modules.research.paper_budget import settle
from app.modules.research.research import Profile, budget
from app.workers import tasks

PROJECT = "tpfix011sandbox"
DB = PROJECT + "-db-1"
pytestmark = pytest.mark.skipif(
    os.getenv("PAPER_SANDBOX_TESTS") != "1", reason="explicit sandbox opt-in required"
)
A = dict(id="a", mode="PAPER", version=1)
B = dict(A, id="b")


def verify():
    if (os.getenv("COMPOSE_PROJECT_NAME"), os.getenv("OFFLINE"), os.getenv("ISOLATED")) != (
        PROJECT,
        "true",
        "1",
    ):
        pytest.fail("Wrong project or missing isolation")

    def inspect(*args):
        return subprocess.check_output(["docker", *args], text=True).strip()

    label = inspect("inspect", "--format", '{{index .Config.Labels "com.docker.compose.project"}}', DB)
    networks = inspect("inspect", "--format", "{{range $k,$v := .NetworkSettings.Networks}}{{$k}}{{end}}", DB)
    if (
        label != PROJECT
        or networks != PROJECT + "_core"
        or inspect("network", "inspect", "--format", "{{.Internal}}", networks) != "true"
    ):
        pytest.fail("Sandbox network mismatch")


class Rows(list):
    def mappings(self):
        return self

    def first(self):
        return next(iter(self), None)


class Session:
    """Bind SQLAlchemy text through psycopg literals, keep one psql process per transaction."""

    def __init__(self, proc):
        self.proc = proc
        self.info = {"actor": "offline"}

    @contextmanager
    def begin(self):
        self.query("begin")
        try:
            yield self
        except Exception:
            self.query("rollback")
            raise
        self.query("commit")

    def query(self, s):
        marker = uuid4().hex
        self.proc.stdin.write(s + ";\n\\echo " + marker + "\n")
        self.proc.stdin.flush()
        rows = Rows()
        for line in self.proc.stdout:
            if line.strip() == marker:
                return rows
            r = json.loads(line)
            for name in ("created", "stamp"):
                if r.get(name):
                    r[name] = datetime.fromisoformat(r[name])
            rows.append(r)
        raise RuntimeError(self.proc.stderr.read())

    def execute(self, stmt, params):
        query = str(stmt.compile(dialect=postgresql.dialect())) % {
            k: Literal(v).as_string() for k, v in params.items()
        }
        if query.lstrip().lower().startswith("select"):
            query = "select row_to_json(r) from (" + query + ") r"
        elif " returning " in query.lower():
            query = "with r as (" + query + ") select row_to_json(r) from r"
        return self.query(query)


@contextmanager
def session():
    cmd = [
        "docker",
        "exec",
        "-i",
        "-e",
        "ISOLATED=1",
        "-e",
        "OFFLINE=true",
        "-e",
        "PGPASSFILE=/dev/null",
        "-u",
        "postgres",
        DB,
        "psql",
        "-X",
        "-h",
        "/var/run/postgresql",
        "-w",
        "-qAt",
        "-v",
        "ON_ERROR_STOP=1",
        "-d",
        "paper",
    ]
    with subprocess.Popen(
        cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf8"
    ) as proc:
        c = Session(proc)
        try:
            c.query("set statement_timeout='12s'")
            assert one(c, "select current_database() as db,version_num from alembic_version") == dict(
                db="paper", version_num="011"
            )
            yield c
        finally:
            proc.stdin.close()


@pytest.fixture
def sandbox():
    verify()
    with session() as admin:
        name = "paper_check_" + uuid4().hex
        admin.query("create schema " + name)
        admin.query("set search_path to " + name)
        admin.query("create table docs (like public.docs including defaults including indexes)")
        admin.query("create table events as select * from public.events with no data")
        admin.query("create table jobs (like public.jobs including defaults including indexes)")
        admin.query("create table accounts (like public.accounts including defaults including indexes)")
        admin.query("insert into accounts(id,mode,enabled) values ('a','PAPER',true)")
        try:
            yield name
        finally:
            # Only objects just created here. No cascade, public writes or shared test fixture.
            for table in ("docs", "events", "jobs", "accounts"):
                admin.query(f"drop table {name}.{table}")
            admin.query("drop schema " + name)


@contextmanager
def transaction(schema, commit=False):
    with session() as c:
        c.query("begin")
        c.query("set local search_path to " + schema)
        yield c
        c.query("commit" if commit else "rollback")


def local(**overrides):
    return Profile(
        **(
            dict(
                name="test",
                model="local",
                provider="Ollama",
                context=90,
                output=10,
                price=".01",
                daily=100,
                monthly=100,
                task="Bericht",
            )
            | overrides
        )
    )


def cloud(**overrides):
    return local(**(dict(provider="OpenAI", model="gpt-6-luna", price=".001", cloud=True) | overrides))


def cost(c, a, key, value, actual=None, provider="Ollama"):
    body = dict(estimate=value, provider=provider, task="Bericht")
    if actual is not None:
        body.update(actual=actual)
    put(c, a, "costs", key, body, "DONE" if actual is not None else "RESERVED")


def test_gateway_permissions(sandbox):
    # Roll back synthetic records against the actual sandbox triggers. No role definitions change.
    with transaction("public") as c:
        a = dict(A, id="qa-" + uuid4().hex)
        sql(c, "insert into accounts(id,mode,current_run) values(:id,'PAPER',false)", id=a["id"])
        c.query("set local role gateway")
        put(c, a, "model-health", "offline", dict(failures=0), "CLOSED")
        put(c, a, "model-runs", "offline", dict(test=True))
        reservation = put(
            c, a, "costs", "qa", dict(estimate="1", provider="Ollama", task="Bericht"), "RESERVED"
        )
        assert settle(c, a, reservation, 7, local()) == D(".07")
        assert doc(c, a, "costs", "qa")["created"] == reservation["created"]


def test_limits(sandbox):
    with transaction(sandbox) as c:
        # A completed historical direct insert, not an unresolved reservation.
        cost(c, B, "past", "15", "14")
        sql(
            c,
            "update docs set created=date_trunc('month',clock_timestamp(),'UTC')-interval '1 microsecond' where id='past'",
        )
        cost(c, B, "old", "1", "7")
        cost(c, A, "pending", "7", provider="OpenAI")
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, A, cloud(), "blocked")
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, A, local(price=".01000000000000000000000000000001"), "excess")
        exact = budget(c, A, local(), "exact")
        assert settle(c, A, exact, 2, local()) == D(".02")
        with pytest.raises(Problem, match="Reservierung"):
            settle(c, A, exact, 2, local())
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, B, local(price=".00001"), "extra")
        budget(c, B, local(price=None), "free")


def test_provider_task_history(sandbox):
    with transaction(sandbox) as c:
        cost(c, B, "other", "7", "1")
        for limit in ("daily", "monthly", "task_daily", "task_monthly"):
            with pytest.raises(Problem, match="budget"):
                budget(c, A, local(**{limit: 7}), limit)
        budget(c, A, local(task="Übersetzung", task_daily=1), "first")
        with pytest.raises(Problem, match="bereits"):
            budget(c, A, local(), "first")
        assert len(docs(c, A, "costs")) == 1


def test_invalid_cost_history(sandbox):
    with transaction(sandbox) as c:
        cost(c, B, "bad", "1")
        for body in (
            {"actual": "1"},
            dict(task="Bericht", provider="OpenAI", estimate="1", actual=None),
            None,
        ):
            sql(c, "update docs set body=:b where id='bad'", b=enc(body))
            with pytest.raises(Problem):
                budget(c, A, local(), "fail")
        assert not docs(c, A, "costs")


@pytest.mark.parametrize("same_provider", [False, True])
def test_concurrent_aggregate(sandbox, same_provider):
    barrier = threading.Barrier(2, timeout=10)

    def attempt(pair):
        a, p = pair
        with transaction(sandbox, commit=True) as c:
            barrier.wait()
            try:
                budget(c, a, p, "race")
            except Problem as exc:
                assert "Gesamtbudget" in str(exc)
                return False
            return True

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert (
            sum(pool.map(attempt, [(A, cloud() if same_provider else local(price=".08")), (B, cloud())])) == 1
        )
    with transaction(sandbox) as c:
        assert len(docs(c, A, "costs") + docs(c, B, "costs")) == 1


def test_failure_retains_reservation(sandbox, monkeypatch):
    class SandboxEngine:
        def begin(self):
            return transaction(sandbox, commit=True)

    called = []

    def fail(*args, **kwargs):
        called.append(1)
        raise httpx.ReadTimeout("synthetic")

    monkeypatch.setattr(tasks, "read_connection", lambda *args: {"token": "fake"})
    monkeypatch.setattr(tasks, "secret", lambda *args: pytest.fail("credential read"))
    monkeypatch.setattr(httpx.Client, "post", fail)
    monkeypatch.setattr(tasks, "engine", lambda mode: SandboxEngine())
    with transaction(sandbox, commit=True) as c:
        p = cloud(price=".000001", context=4096, output=512)
        put(c, A, "models", "draft", p.model_dump(), "DRAFT")
    with transaction(sandbox) as c:
        j = dict(id="fail", body=dict(id="draft", test=True, version=1), task="model", attempts=1)
        with pytest.raises(Problem, match="Zeitlimit"):
            tasks.handle(c, A, j, None)
    with transaction(sandbox) as c:
        assert doc(c, A, "costs", "fail-1")["state"] == "RESERVED"
        assert not docs(c, A, "model-runs")
        assert called == [1]


def test_queued_report(sandbox, monkeypatch):
    from app.modules.research import paper_cloud, paper_models
    from app.web.actions import action

    class SandboxEngine:
        def begin(self):
            return transaction(sandbox, commit=True)

    # A draft anchors the row lock. The active profile is synthetic and in memory only.
    p = local(price=".0001", context=4096, output=512)

    def lookup(c, a, kind, key):
        if kind == "models" and key == "stub":
            return dict(id=key, body=p.model_dump(), version=5, state="ACTIVE")
        return doc(c, a, kind, key)

    def respond(self, url, **kwargs):
        assert url == "http://ollama:11434/api/chat"
        with transaction(sandbox) as independent:
            assert docs(independent, A, "costs")[0]["state"] == "RESERVED"
        result = enc(dict(sources=["reports/2001-12-31.1"], summary="Offline", caveats="Keine Echtgelder"))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=dict(message=dict(content=result), prompt_eval_count=5, eval_count=3),
        )

    monkeypatch.setattr(tasks, "doc", lookup)
    monkeypatch.setattr(paper_models, "doc", lookup)
    monkeypatch.setattr(paper_cloud, "doc", lookup)
    monkeypatch.setattr(tasks, "engine", lambda mode: SandboxEngine())
    monkeypatch.setattr(tasks, "read_connection", lambda *args: None)
    monkeypatch.setattr(tasks, "secret", lambda *args: pytest.fail("credential read"))
    monkeypatch.setattr(httpx.Client, "post", respond)
    day = "2001-12-31"
    with transaction(sandbox, commit=True) as setup:
        put(setup, A, "models", "stub", p.model_dump(), "DRAFT")
    with session() as c:
        c.query("set search_path to " + sandbox)
        with c.begin():
            report = put(
                c, A, "reports", day, dict(day=day, net="5", economic="4", cost="1", rejected=1), "CLOSED"
            )
            action(c, A, dict(role="owner"), "reports/" + day + "/analyse", dict(profile="stub"), "POST")
        assert tasks.work(c, "gateway")
        assert one(c, "select status from jobs")["status"] == "DONE"
        assert one(c, "select count(*) as n from jobs")["n"] == 1
        assert doc(c, A, "reports", day) == report
        run = docs(c, A, "model-runs")[0]["body"]
        assert run["inputs"] == [dict(kind="reports", id=day, version=1)] and run["task"] == "Bericht"
        assert run["result"]["summary"] == "Offline" and run["profile"]["version"] == 5
        audit = one(c, "select body from events where kind='model-runs.changed'")["body"]["after"]
        assert audit["task"] == "Bericht" and "result" not in audit and "profile" not in audit
        cost = docs(c, A, "costs")[0]
        assert cost["state"] == "DONE" and D(cost["body"]["actual"]) == D(".0008")
        assert one(c, "select count(*) as n from docs where kind<>'models'")["n"] == 3


def test_month_boundary_and_bad_timestamps(sandbox):
    with transaction(sandbox) as c:
        c.query("set local timezone='Pacific/Auckland'")
        cost(c, B, "boundary", "15")
        sql(c, "update docs set created=date_trunc('month',clock_timestamp(),'UTC') where id='boundary'")
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, A, local(), "at-start")
        sql(c, "update docs set created=clock_timestamp()+interval '1 day' where id='boundary'")
        with pytest.raises(Problem, match="Kostenzeit"):
            budget(c, A, local(), "future")
        sql(c, "update docs set created=null where id='boundary'")
        with pytest.raises(Problem, match="Kostenzeit"):
            budget(c, A, local(), "unknown")
        assert not docs(c, A, "costs")


def test_stale_snapshot_is_not_admitted(sandbox):
    with transaction(sandbox) as c:
        c.query("set transaction isolation level repeatable read")
        with pytest.raises(Problem, match="Budgetkontext"):
            budget(c, A, local(), "stale")
        assert not docs(c, A, "costs")


@pytest.fixture
def cloud_case(sandbox, monkeypatch):
    from app.core.db import now
    from app.modules.research import paper_cloud, paper_models

    user = dict(role="owner", name="synthetic", mfa_at=now())
    day = "2000-01-01"
    calls = []

    class SandboxEngine:
        def begin(self):
            return transaction(sandbox, commit=True)

    def lookup(c, a, kind, key):
        # The disposable row remains DRAFT. Only this mock presents an active profile.
        r = doc(c, a, kind, key)
        if kind == "models" and key == "stub" and r and r["state"] == "DRAFT":
            return dict(r, state="ACTIVE")
        return r

    for module in (paper_cloud, paper_models, tasks):
        monkeypatch.setattr(module, "doc", lookup)
    monkeypatch.setattr(tasks, "engine", lambda mode: SandboxEngine())
    monkeypatch.setattr(tasks, "secret", lambda *args: pytest.fail("credential read"))
    monkeypatch.setattr(tasks, "read_connection", lambda k: dict(token="synthetic"))
    monkeypatch.setattr(
        httpx.HTTPTransport, "handle_request", lambda *args, **kw: pytest.fail("external traffic")
    )

    def respond(self, url, **kw):
        calls.append(url)
        text = enc(dict(summary="Test", caveats="Beispiel", sources=["reports/" + day + ".1"]))
        data = dict(
            status="completed",
            usage=dict(total_tokens=9),
            output=[dict(content=[dict(type="output_text", text=text)])],
        )
        return httpx.Response(200, request=httpx.Request("POST", url), json=data)

    monkeypatch.setattr(httpx.Client, "post", respond)
    with transaction(sandbox, commit=True) as c:
        sql(c, "update accounts set enabled=true where id='a'")
        put(c, A, "models", "stub", cloud(price=".000001", context=4096, output=512).model_dump(), "DRAFT")
        put(c, A, "reports", day, dict(day=day, net="2", economic="1", cost="1", rejected=0), "CLOSED")
        preview = paper_cloud.preview(c, A, user, "reports", day, "stub")
    request = dict(
        kind="reports",
        key=day,
        profile="stub",
        version=0,
        task="Bericht",
        provider="OpenAI",
        data_class="CLOUD",
        source_rights="OWNED",
        rights_ref="OFFLINE-001",
        fingerprint=preview["scope"]["fingerprint"],
    )
    return user, request, calls


def queue_cloud(schema, case):
    from app.web.actions import action

    user, request, _ = case
    with transaction(schema, commit=True) as c:
        accepted = action(c, A, user, "paper-cloud/grant", request, "POST")
        result = action(c, A, user, "reports/" + request["key"] + "/analyse", dict(profile="stub"), "POST")
        j = one(c, "select * from jobs where id=:id", id=result["id"])
        return dict(id=accepted["id"], version=accepted["version"]), dict(j, attempts=1)


def test_cloud_concurrent_decisions(sandbox, cloud_case):
    from app.web.actions import action

    user, request, calls = cloud_case
    barrier = threading.Barrier(2, timeout=8)

    def grant(i):
        with transaction(sandbox, commit=True) as c:
            barrier.wait()
            try:
                action(c, A, user, "paper-cloud/grant", dict(request, rights_ref=f"OFFLINE-{i}"), "POST")
            except Problem as exc:
                assert exc.status == 409
                return False
            return True

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(grant, [1, 2])) == 1
    with transaction(sandbox) as c:
        assert len(docs(c, A, "releases")) == 1
        assert one(c, "select count(*) as n from events where kind='releases.changed'")["n"] == 1
        assert not calls


def wait_blocked(c, pid):
    import time

    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if one(c, "select cardinality(pg_blocking_pids(:worker)) as n", worker=pid)["n"]:
            return
        time.sleep(0.02)
    pytest.fail("Worker did not wait for lock")


@pytest.mark.parametrize("change", ["revoke", "input", "profile"])
def test_waiting_dispatch(sandbox, cloud_case, monkeypatch, change):
    from app.web.actions import action

    user, request, calls = cloud_case
    rev, j = queue_cloud(sandbox, cloud_case)
    waiting = threading.Event()
    process = []

    def reserve(c, *args):
        process.append(one(c, "select pg_backend_pid() as pid")["pid"])
        waiting.set()
        return budget(c, *args)

    monkeypatch.setattr(tasks, "budget", reserve)

    def run():
        with transaction(sandbox) as c:
            with pytest.raises(Problem):
                tasks.handle(c, A, j, None)

    with ThreadPoolExecutor(1) as pool:
        with transaction(sandbox, commit=True) as holder:
            sql(holder, "select pg_advisory_xact_lock(740501)")
            pending = pool.submit(run)
            assert waiting.wait(6)
            wait_blocked(holder, process[0])
            if change == "revoke":
                action(holder, A, user, "paper-cloud/revoke", rev, "POST")
            elif change == "input":
                sql(holder, "update docs set body=jsonb_set(body,'{net}','99') where kind='reports'")
            else:
                sql(holder, "update docs set version=version+1 where kind='models'")
        pending.result(timeout=8)
    with transaction(sandbox) as c:
        assert not calls and not docs(c, A, "model-runs")
        assert docs(c, A, "costs")[0]["state"] == "RESERVED"


def test_revoke_during_final_lock(sandbox, cloud_case, monkeypatch):
    from app.modules.research import paper_cloud
    from app.web.actions import action

    user, _, calls = cloud_case
    rev, j = queue_cloud(sandbox, cloud_case)
    original = paper_cloud.locked_dispatch
    waiting = threading.Event()
    proceed = threading.Event()
    process = []

    def locked(c, *args):
        process.append(one(c, "select pg_backend_pid() as pid")["pid"])
        waiting.set()
        assert proceed.wait(6)
        return original(c, *args)

    monkeypatch.setattr(paper_cloud, "locked_dispatch", locked)

    def run():
        with transaction(sandbox) as c:
            with pytest.raises(Problem, match="widerrufen"):
                tasks.handle(c, A, j, None)

    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(run)
        assert waiting.wait(6)
        with transaction(sandbox, commit=True) as c:
            action(c, A, user, "paper-cloud/revoke", rev, "POST")
            proceed.set()
            wait_blocked(c, process[0])
        pending.result(timeout=8)
    assert not calls


def test_approved_sandbox_dispatch(sandbox, cloud_case):
    from app.modules.research import paper_cloud

    user, _, calls = cloud_case
    rev, j = queue_cloud(sandbox, cloud_case)
    with transaction(sandbox, commit=True) as c:
        assert len(paper_cloud.outstanding(c, A, user)) == 1
        run = tasks.handle(c, A, j, None)
        assert run["body"]["inputs"][0]["grant"]["id"] == rev["id"]
        assert calls == ["https://api.openai.com/v1/responses"]
        assert docs(c, A, "costs")[0]["state"] == "DONE"
        assert not docs(c, A, "approvals")
        assert one(c, "select count(*) as n from jobs")["n"] == 1


def test_existing_roles_allow_only_needed_access(sandbox):
    # Exercise the existing triggers on a dummy tombstone. Never store a usable grant in public.
    with transaction("public") as c:
        a = dict(A, id="qa-" + uuid4().hex)
        sql(c, "insert into accounts(id,mode,current_run) values(:id,'PAPER',false)", id=a["id"])
        c.query("set local role web")
        key = "paper-cloud-" + uuid4().hex
        put(c, a, "releases", key, dict(test=True), "CLOUD_REVOKED")
        c.query("set local role gateway")
        assert (
            one(
                c,
                "select state from docs where aid=:aid and kind='releases' and id=:id for share",
                aid=a["id"],
                id=key,
            )["state"]
            == "CLOUD_REVOKED"
        )


def test_inflight_precedes_revocation(sandbox, cloud_case, monkeypatch):
    from app.modules.research import paper_cloud
    from app.web.actions import action

    user, _, calls = cloud_case
    rev, j = queue_cloud(sandbox, cloud_case)
    entered = threading.Event()
    finish = threading.Event()
    revoking = threading.Event()
    process = []
    post = httpx.Client.post

    def wait_for_revoke(*args, **kwargs):
        entered.set()
        assert finish.wait(8)
        return post(*args, **kwargs)

    monkeypatch.setattr(httpx.Client, "post", wait_for_revoke)

    def run():
        with transaction(sandbox, commit=True) as c:
            tasks.handle(c, A, j, None)

    def revoke():
        with transaction(sandbox, commit=True) as c:
            process.append(one(c, "select pg_backend_pid() as pid")["pid"])
            revoking.set()
            action(c, A, user, "paper-cloud/revoke", rev, "POST")

    with ThreadPoolExecutor(2) as pool:
        running = pool.submit(run)
        assert entered.wait(6)
        pending = pool.submit(revoke)
        assert revoking.wait(6)
        with transaction(sandbox) as observer:
            wait_blocked(observer, process[0])
        finish.set()
        running.result(timeout=8)
        pending.result(timeout=8)
    with transaction(sandbox) as c:
        assert not paper_cloud.outstanding(c, A, user)
        with pytest.raises(Problem, match="widerrufen"):
            tasks.handle(c, A, dict(j, attempts=2), None)
        assert len(calls) == len(docs(c, A, "costs")) == len(docs(c, A, "model-runs")) == 1


def test_offline_cloud_dialogs():
    from pathlib import Path

    from playwright.sync_api import sync_playwright

    from app.web.routers.pages import templates

    verify()
    template = templates.env.from_string("""
    {% from 'partials/forms.html' import open, select with context %}
    {% from 'partials/modal.html' import dialog with context %}
    {% include 'partials/paper_analysis.html' %}
    {% include 'settings/partials/cloud_grants.html' %}""")
    scope = dict(
        account="a",
        profile="m",
        model="example",
        task="Bericht",
        key="2001-12-31",
        kind="reports",
        provider="OpenAI",
        fingerprint="f" * 64,
        input_version=2,
        profile_version=3,
        actor="Mock",
        rights_ref="QA-123",
        expires="2002-01-01",
    )
    preview = dict(
        scope=scope, version=0, state="BLOCKED", messages=[dict(role="user", content="<em>Mock</em>")]
    )
    identifier = "paper-cloud-" + "b" * 64
    html = template.render(
        a=A,
        id=scope["key"],
        kind="reports",
        label="Test",
        profiles={"m": "Test"},
        cloud_profiles={"m": "Test", "n": "Other"},
        cloud_grants=[dict(id=identifier, body=scope, version=3)],
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True, viewport=dict(width=360, height=820))
        page.set_default_timeout(3500)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))
        page.route(
            "https://tpfix011sandbox.invalid/",
            lambda route: route.fulfill(
                content_type="text/html; charset=utf-8",
                body='<body data-account="a" data-mode="PAPER">' + html + "</body>",
            ),
        )
        page.goto("https://tpfix011sandbox.invalid/")
        page.add_style_tag(path="app/static/css/site.css")
        page.evaluate(
            """preview => {
            window.sent=[];
            window.notifications={success:()=>'',reload:()=>{}};
            window.fetch=async (path,options) => {
                if (options.body) sent.push([path,JSON.parse(options.body)]);
                return {ok:true,json:async()=>preview};
            };
        }""",
            preview,
        )
        for script in ("forms", "desk"):
            page.add_script_tag(content=Path(f"app/static/js/{script}.js").read_text("utf8"))
        page.locator("button[data-open^=cloud]").click()
        panel = page.locator("dialog[open]")
        assert panel.locator(".primary").is_disabled()
        panel.locator("[data-projection]").click()
        assert "<em>Mock</em>" in panel.locator("pre").inner_text() and not panel.locator("em").count()
        assert not page.evaluate("sent.length")
        panel.locator("[name=data_class]").check()
        panel.locator("select").select_option("n")
        assert panel.locator(".primary").is_disabled() and not panel.locator("[name=data_class]").is_checked()
        panel.locator("select").select_option("m")
        panel.locator("[data-projection]").click()
        for name in ("data_class", "source_rights"):
            panel.locator(f"[name={name}]").check()
        panel.locator("[name=rights_ref]").fill("QA-123")
        panel.locator(".primary").click()
        assert not panel.locator("[role=alert]").inner_text(), errors
        page.wait_for_function("sent.length===1")
        path, body = page.evaluate("sent[0]")
        assert path == "/api/v1/paper-cloud/grant" and body["version"] == 0
        assert body["fingerprint"] == scope["fingerprint"] and body["source_rights"] == "OWNED"
        assert "messages" not in body and "Mock" not in enc(body)
        panel.locator(".modal-close").click()
        page.locator("button[data-open^=revoke]").click()
        panel.locator(".primary").click()
        page.wait_for_function("sent.length===2")
        assert page.evaluate("sent[1]") == ["/api/v1/paper-cloud/revoke", dict(id=identifier, version=3)]
        assert not errors
        browser.close()
