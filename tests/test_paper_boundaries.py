"""Month boundaries and revocation races in the same guarded, offline scratch schema."""

import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from decimal import Decimal as D

import httpx
import pytest
from test_paper_sandbox import (
    A,
    B,
    cloud,
    local,
    transaction,
    wait_blocked,
)
from test_paper_sandbox import cloud_case as cloud_case
from test_paper_sandbox import pytestmark as pytestmark
from test_paper_sandbox import sandbox as sandbox

from app.core.db import Problem, doc, docs, enc, one, put, sql
from app.modules.research import paper_budget, paper_cloud
from app.modules.research.research import Source, article, budget
from app.web.actions import action
from app.workers import tasks

BEFORE = datetime.fromisoformat("2025-12-31T23:59:59.999999+00:00")
AFTER = datetime.fromisoformat("2026-01-01T00:00:00+00:00")
LATER = datetime.fromisoformat("2026-02-01T00:00:00+00:00")


@pytest.fixture
def period(sandbox, cloud_case, monkeypatch):
    # Only synthetic cost timestamps change. Keep the PostgreSQL lock and isolation checks.
    clock = [BEFORE]
    read_clock = paper_budget.database_time

    def stamp(c):
        read_clock(c)
        return clock[0]

    def create(c, a, kind, key, *args):
        assert kind == "costs"
        put(c, a, kind, key, *args)
        sql(
            c,
            "update docs set created=:ts where aid=:a and kind='costs' and id=:id",
            ts=clock[0],
            a=a["id"],
            id=key,
        )
        return doc(c, a, kind, key)

    monkeypatch.setattr(paper_budget, "database_time", stamp)
    monkeypatch.setattr(paper_budget, "put", create)
    return clock


def draft(schema, p):
    with transaction(schema, commit=True) as c:
        put(c, A, "models", "test", p.model_dump(), "DRAFT")
    return dict(id="roll", task="model", body=dict(id="test", version=1, test=True), attempts=1)


@pytest.mark.parametrize("provider", ["OpenAI", "Ollama"])
def test_no_dispatch_from_old_reservation(sandbox, cloud_case, period, monkeypatch, provider):
    p = (cloud if provider == "OpenAI" else local)(price=".0004", context=4096, output=512)
    j = draft(sandbox, p)

    def cross_month(name):
        with transaction(sandbox) as c:
            assert doc(c, A, "costs", "roll-1")["state"] == "RESERVED"
        period[0] = AFTER
        return dict(token="mock") if name == "openai" else None

    monkeypatch.setattr(tasks, "read_connection", cross_month)
    with transaction(sandbox) as c, pytest.raises(Problem, match="Budgetzeitraum"):
        tasks.handle(c, A, j, None)
    with transaction(sandbox) as c:
        assert not cloud_case[2] and not docs(c, A, "model-runs")
        assert doc(c, A, "costs", "roll-1")["created"] == BEFORE
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, B, local(price=".15"), "new")


def test_uncertain_timeout_survives_multiple_months(sandbox, cloud_case, period, monkeypatch):
    p = cloud(price=".0004", context=4096, output=512)
    j = draft(sandbox, p)

    def timeout(*args, **kwargs):
        period[0] = AFTER
        raise httpx.ReadTimeout("unknown")

    monkeypatch.setattr(httpx.Client, "post", timeout)
    with transaction(sandbox) as c, pytest.raises(Problem, match="Zeitlimit"):
        tasks.handle(c, A, j, None)
    for stamp in (AFTER, LATER):
        period[0] = stamp
        with transaction(sandbox) as c:
            cost = doc(c, A, "costs", "roll-1")
            assert cost["state"] == "RESERVED" and paper_budget.charge(cost) == D("10.0352")
            with pytest.raises(Problem, match="Gesamtbudget"):
                budget(c, B, p, "retry")
            with pytest.raises(Problem, match="Aufgabenbudget"):
                budget(c, B, cloud(price=".000001", task_daily=10), "small")


def test_competing_during_and_after_settlement(sandbox, cloud_case, period, monkeypatch):
    p = cloud(price=".0004", context=4096, output=512)
    j = draft(sandbox, p)
    entered = threading.Event()
    resume = threading.Event()

    def post(self, url, **kwargs):
        assert period[0] == BEFORE
        entered.set()
        assert resume.wait(10)
        part = dict(type="output_text", text=enc(dict(summary="ok", caveats="mock", sources=["synthetic"])))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=dict(status="completed", output=[dict(content=[part])], usage=dict(total_tokens=10)),
        )

    monkeypatch.setattr(httpx.Client, "post", post)

    def run():
        with transaction(sandbox, commit=True) as c:
            tasks.handle(c, A, j, None)

    barrier = threading.Barrier(2, timeout=5)

    def compete(i):
        with transaction(sandbox, commit=True) as c:
            barrier.wait()
            try:
                budget(c, B, local(price=".049648"), "other-" + str(i))
                return True
            except Problem as exc:
                assert "Gesamtbudget" in str(exc)
                return False

    with ThreadPoolExecutor(3) as pool:
        work = pool.submit(run)
        assert entered.wait(6)
        period[0] = AFTER
        try:
            assert sum(pool.map(compete, [1, 2])) == 1
        finally:
            resume.set()
        work.result(timeout=8)
    with transaction(sandbox) as c:
        cost = doc(c, A, "costs", "roll-1")
        assert cost["state"] == "DONE" and cost["created"] == BEFORE
        assert datetime.fromisoformat(cost["body"]["settled_at"]) == AFTER
        assert D(cost["body"]["actual"]) == D(".004") and paper_budget.charge(cost) == D("10.0352")
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, B, local(price=".00001"), "extra")
    period[0] = LATER
    with transaction(sandbox) as c:
        budget(c, A, p, "again")  # the old DONE has ended, the other reservation still counts


def test_no_stale_settlement_or_dispatch(sandbox, cloud_case, period):
    p = local()
    with transaction(sandbox, commit=True) as c:
        cost = budget(c, A, p, "bumped")
    with transaction(sandbox, commit=True) as c:
        sql(c, "update docs set body=jsonb_set(body,'{estimate}','12') where kind='costs'")
    with transaction(sandbox) as c:
        with pytest.raises(Problem, match="Reservierung"):
            paper_budget.before_send(c, A, cost, p)
        with pytest.raises(Problem, match="Reservierung"):
            paper_budget.settle(c, A, cost, 1, p)
        assert paper_budget.charge(doc(c, A, "costs", "bumped")) == 12


def news_job(schema, user, task):
    with transaction(schema, commit=True) as c:
        p = cloud(task=task, price=".000001", context=4096, output=512)
        put(c, A, "models", "stub", p.model_dump(), "DRAFT", 1)
        articles = []
        for n in ("left", "right"):
            src = Source(
                name=n, type="JSON", url="https://offline.invalid/" + n, category="Krypto", license="CLOUD"
            )
            put(c, A, "sources", n, src.model_dump())
            raw = dict(source=n, text="Bitcoin Test " + n, external=n, license="CLOUD")
            stored = article(c, A, raw)
            articles.append((stored["id"], raw))
        args = dict(profile="stub")
        if task == "Gegenprüfung":
            args["counter"] = articles[1][0]
        result = action(c, A, user, "news/" + articles[0][0] + "/analyse", args, "POST")
        job = one(c, "select * from jobs where id=:id", id=result["id"])
        return dict(job, attempts=1), articles


def revoke_news(c, user, entry, change):
    key, raw = entry
    if change == "article":
        article(c, A, dict(raw, retracted=True))
    elif change == "rights":
        article(c, A, dict(raw, license="LOCAL"))
    elif change == "retention":
        # The existing web retention statement removes the text without bumping version.
        sql(c, "update docs set body=body-'text' where kind='news' and id=:id", id=key)
    elif change == "correction":
        sql(
            c,
            "update docs set body=jsonb_set(body,'{text}','\"changed\"') where kind='news' and id=:id",
            id=key,
        )
    else:
        data = dict(version=1, license="LOCAL") if change == "source" else dict(version=1, state=change)
        action(c, A, user, "sources/" + raw["source"], data, "PATCH")


@pytest.mark.parametrize(
    "task,n,change",
    [
        ("Klassifikation", 0, "article"),
        ("Übersetzung", 0, "source"),
        ("Entitäten", 0, "PAUSED"),
        ("Gegenprüfung", 0, "rights"),
        ("Gegenprüfung", 1, "article"),
        ("Gegenprüfung", 1, "source"),
        ("Gegenprüfung", 1, "ARCHIVED"),
        ("Gegenprüfung", 1, "retention"),
        ("Gegenprüfung", 0, "correction"),
    ],
)
def test_news_revoked_after_restore(sandbox, cloud_case, monkeypatch, task, n, change):
    user, _, calls = cloud_case
    j, items = news_job(sandbox, user, task)
    original = paper_cloud.locked_dispatch
    ready = threading.Event()
    changed = threading.Event()
    process = []

    def delayed(c, *args):
        process.append(one(c, "select pg_backend_pid() as pid")["pid"])
        ready.set()
        assert changed.wait(8)
        return original(c, *args)

    monkeypatch.setattr(paper_cloud, "locked_dispatch", delayed)

    def run():
        with transaction(sandbox) as c, pytest.raises(Problem):
            tasks.handle(c, A, j, None)

    with ThreadPoolExecutor(1) as pool:
        pending = pool.submit(run)
        assert ready.wait(6)
        with transaction(sandbox, commit=True) as writer:
            revoke_news(writer, user, items[n], change)
            changed.set()
            wait_blocked(writer, process[0])
        pending.result(timeout=8)
    with transaction(sandbox) as c:
        assert not calls and not docs(c, A, "model-runs")
        assert docs(c, A, "costs")[0]["state"] == "RESERVED"
        assert one(c, "select count(*) as n from jobs")["n"] == 1


@pytest.mark.parametrize("change", ["source", "article"])
def test_news_inflight_then_revoked(sandbox, cloud_case, monkeypatch, change):
    user, _, calls = cloud_case
    j, items = news_job(sandbox, user, "Gegenprüfung")
    entered = threading.Event()
    finish = threading.Event()
    ready = threading.Event()
    process = []

    def post(self, url, **kw):
        calls.append(url)
        entered.set()
        assert finish.wait(8)
        refs = ["news/" + r[0] + ".1" for r in items]
        result = dict(verdict="UNCLEAR", rationale="Mock", sources=refs)
        part = dict(type="output_text", text=enc(result))
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=dict(status="completed", usage=dict(total_tokens=10), output=[dict(content=[part])]),
        )

    monkeypatch.setattr(httpx.Client, "post", post)

    def run():
        with transaction(sandbox, commit=True) as c:
            tasks.handle(c, A, j, None)

    def revoke():
        with transaction(sandbox, commit=True) as c:
            process.append(one(c, "select pg_backend_pid() as pid")["pid"])
            ready.set()
            revoke_news(c, user, items[1], change)

    with ThreadPoolExecutor(2) as pool:
        running = pool.submit(run)
        assert entered.wait(6)
        pending = pool.submit(revoke)
        try:
            assert ready.wait(6)
            with transaction(sandbox) as observer:
                wait_blocked(observer, process[0])
        finally:
            finish.set()
        running.result(timeout=8)
        pending.result(timeout=8)
    with transaction(sandbox) as c:
        with pytest.raises(Problem):
            tasks.handle(c, A, dict(j, attempts=2), None)
        assert calls == ["https://api.openai.com/v1/responses"]
        assert len(docs(c, A, "costs")) == len(docs(c, A, "model-runs")) == 1


def test_retracted_article_not_reactivated_by_late_delivery(sandbox, cloud_case):
    user, _, _ = cloud_case
    _, items = news_job(sandbox, user, "Klassifikation")
    with transaction(sandbox, commit=True) as c:
        revoke_news(c, user, items[0], "article")
    with transaction(sandbox) as c:
        row = article(c, A, dict(items[0][1], text="late edit"))
        assert row["state"] == "RETRACTED" and row["version"] == 2


def test_settlement_waits_across_midnight(sandbox, period):
    p = local(price=".12")
    with transaction(sandbox, commit=True) as c:
        reservation = budget(c, A, p, "old")
    process = []
    entered = threading.Event()

    def close():
        with transaction(sandbox, commit=True) as c:
            process.append(one(c, "select pg_backend_pid() as pid")["pid"])
            entered.set()
            paper_budget.settle(c, A, reservation, 3, p)

    with ThreadPoolExecutor(1) as pool:
        with transaction(sandbox) as writer:
            one(writer, "select id from docs where kind='costs' and id='old' for update")
            work = pool.submit(close)
            assert entered.wait(5)
            wait_blocked(writer, process[0])
            period[0] = AFTER
        work.result(timeout=8)
    with transaction(sandbox) as c:
        record = doc(c, A, "costs", "old")
        assert record["body"]["settled_at"] == AFTER.isoformat() and paper_budget.charge(record) == 12
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, B, local(price=".031"), "other")


def test_unresolved_legacy_cost(sandbox):
    with transaction(sandbox, commit=True) as c:
        sql(
            c,
            """insert into docs(aid,kind,id,state,version,created,body)
              values('a','costs','lost','DONE',2,:before,:body)""",
            before=BEFORE,
            body=enc(dict(estimate="15", actual="1", task="Bericht", provider="OpenAI")),
        )
    with transaction(sandbox) as c:
        with pytest.raises(Problem, match="Gesamtbudget"):
            budget(c, B, local(), "new")
        sql(c, "update docs set body=jsonb_set(body,'{settled_at}','null') where kind='costs'")
        with pytest.raises(Problem, match="Abschlusszeit"):
            budget(c, B, local(), "corrupt")


def test_rights_only_change_is_not_new_evidence(sandbox, cloud_case):
    user, _, _ = cloud_case
    _, items = news_job(sandbox, user, "Klassifikation")
    key, raw = items[0]
    with transaction(sandbox, commit=True) as c:
        before = doc(c, A, "news", key)
        event = doc(c, A, "events", before["body"]["hash"])
        revoke_news(c, user, items[0], "rights")
    with transaction(sandbox) as c:
        row = article(c, A, raw)
        assert row["version"] == 2 and row["body"]["license"] == "LOCAL"
        assert row["body"]["published"] == before["body"]["published"]
        assert doc(c, A, "events", before["body"]["hash"]) == event
        with pytest.raises(Problem, match="Cloudrechte"):
            action(c, A, user, "news/" + key + "/analyse", dict(profile="stub"), "POST")
