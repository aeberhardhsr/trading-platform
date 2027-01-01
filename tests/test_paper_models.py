"""No database, secrets or network. Exercise the actual command, gateway and HTTP adapters."""

import json
from contextlib import nullcontext
from datetime import timedelta
from decimal import Decimal as D

import httpx
import pytest

from app.core.db import Problem, enc, now
from app.modules.research import paper_budget, paper_cloud, paper_models
from app.modules.research.research import Profile, model
from app.web.actions import action
from app.workers import tasks

A = dict(id="paper-qa", mode="PAPER", version=1)
DAY = "2001-12-30"
CASES = [
    ("Klassifikation", "news", "n", dict(summary="Neutral", direction="UNKNOWN", confidence=0.4)),
    ("Übersetzung", "news", "n", dict(translation="Beispiel", target="de")),
    ("Entitäten", "news", "n", dict(entities=["Bitcoin"])),
    ("Gegenprüfung", "news", "n", dict(verdict="UNCLEAR", rationale="Abweichende Angaben")),
    ("Hypothesen", "hypotheses", "h", dict(hypothesis="Andere Annahme", falsification="Gegenbeispiel")),
    ("Testauswertung", "backtests", "b", dict(findings="Vergleich", limitations="Rückschau")),
    ("Bericht", "reports", DAY, dict(summary="Tagesbericht", caveats="Unvollständig")),
]


def profile(task="Klassifikation", cloud=False, **changes):
    return Profile(
        **(
            dict(
                name="Fake",
                provider="OpenAI" if cloud else "Ollama",
                task=task,
                model="gpt-6-luna" if cloud else "offline",
                cloud=cloud,
                price=".000001" if cloud else None,
                daily=100,
                monthly=100,
            )
            | changes
        )
    )


def row(key, state="ACTIVE", **body):
    return dict(id=key, state=state, version=3, body=body)


@pytest.fixture
def fake(monkeypatch):
    records = {
        ("models", "m"): row("m", **profile().model_dump()),
        ("hypotheses", "h"): row(
            "h",
            assumption="These",
            success="ja",
            abort="nein",
            baseline="B",
            dataset="D",
            author="PRIVATE",
            instance={"policy": "PRIVATE"},
        ),
        ("backtests", "b"): row(
            "b",
            "DONE",
            variants=[
                dict(
                    index=0,
                    status="DONE",
                    result=dict(net=7, drawdown=".1"),
                    baseline=dict(net=5),
                    retrospective=True,
                ),
                dict(index=1, status="FAILED", reason="PRIVATE"),
            ],
            bars=["PRIVATE"],
            holdout="OHNE_ABSCHLUSSTEST",
        ),
        ("reports", DAY): row(
            DAY,
            "CLOSED",
            day=DAY,
            net="9",
            cost="1",
            economic="8",
            rejected=4,
            risks={"id": "PRIVATE"},
            totals=["PRIVATE"],
        ),
    }
    for key, text in [("n", "Bitcoin Nachricht 1"), ("x", "Bitcoin Nachricht 2")]:
        source = "src" + key
        records["news", key] = row(
            key,
            source=source,
            license="CLOUD",
            text=text,
            category="Krypto",
            published=now().isoformat(),
            url="https://PRIVATE",
        )
        records["sources", source] = row(source, license="CLOUD", auth="PRIVATE")
    queue = []
    calls = []

    def lookup(c, a, kind, key):
        assert a == A
        return records.get((kind, key))

    def push(c, a, task, data):
        assert task == "model"
        queue.append(dict(body=data, id="j", task="model", aid=a["id"], attempts=1))
        return "j"

    def write(c, a, kind, key, body, *args):
        assert kind == "model-runs" and (kind, key) not in records
        records[kind, key] = row(key, **body)
        return records[kind, key]

    def reserve(c, a, p, key):
        calls.append("reserve")
        return dict(body=dict(estimate=paper_budget.estimate(p)))

    def deny(*args, **kwargs):
        pytest.fail("Unexpected credential or network access")

    monkeypatch.setattr(paper_models, "job", push)
    monkeypatch.setattr(paper_models, "doc", lookup)
    monkeypatch.setattr(paper_cloud, "doc", lookup)
    monkeypatch.setattr(tasks, "doc", lookup)
    monkeypatch.setattr(tasks, "account", lambda *args: A)
    monkeypatch.setattr(tasks, "engine", lambda mode: type("Fake", (), {"begin": nullcontext}))
    monkeypatch.setattr(tasks, "put", write)
    monkeypatch.setattr(tasks, "budget", reserve)
    monkeypatch.setattr(paper_cloud, "one", lambda *args, **kw: {"id": "mock"})
    monkeypatch.setattr(paper_budget, "before_send", lambda *args: None)
    monkeypatch.setattr(tasks, "secret", deny)
    monkeypatch.setattr(tasks, "read_connection", lambda k: {"token": "synthetic"} if k == "openai" else None)
    monkeypatch.setattr(paper_budget, "settle", lambda c, a, cost, n, p: n * (p.price or 0))
    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", deny)
    return records, queue, calls


def enqueue(fake, task, kind, key, cloud=False):
    records, queue, calls = fake
    records["models", "m"]["body"] = profile(task, cloud).model_dump()
    data = dict(profile="m")
    if task == "Gegenprüfung":
        data["counter"] = "x"
    action(None, A, dict(role="owner"), f"{kind}/{key}/analyse", data, "POST")
    return queue[-1]


@pytest.mark.parametrize(("task", "kind", "key", "answer"), CASES)
def test_worker(fake, monkeypatch, task, kind, key, answer):
    records, queue, calls = fake
    j = enqueue(fake, task, kind, key, cloud=kind == "news")
    assert "PRIVATE" not in enc(j) and "Bitcoin" not in enc(j)
    refs = [f"{kind}/{key}.3"] + (["news/x.3"] if task == "Gegenprüfung" else [])

    def reply(self, url, **kw):
        assert calls == ["reserve"]
        calls.append("post")
        data = kw["json"]
        assert "PRIVATE" not in enc(data) and "tools" not in data
        msg = data.get("messages", data.get("input"))
        inputs = json.loads(msg[1]["content"])
        assert [x["reference"] for x in inputs] == refs
        first = inputs[0]["data"]
        if kind == "news":
            assert "Bitcoin" in first["text"]
            assert url == "https://api.openai.com/v1/responses" and data["store"] is False
        if kind == "hypotheses":
            assert first["assumption"] == "These"
        if kind == "backtests":
            assert first["variants"][0]["baseline"] == "5" and first["variants"][1]["status"] == "FAILED"
        if kind == "reports":
            assert first["economic"] == "8"
        result = enc(dict(answer, sources=refs))
        if "input" in data:
            body = dict(
                status="completed",
                output=[dict(content=[dict(type="output_text", text=result)])],
                usage=dict(total_tokens=12),
            )
        else:
            assert url == "http://ollama:11434/api/chat"
            body = dict(message=dict(content=result), eval_count=10, prompt_eval_count=2)
        return httpx.Response(200, request=httpx.Request("POST", url), json=body)

    monkeypatch.setattr(httpx.Client, "post", reply)
    saved = tasks.handle(None, A, j, None)["body"]
    assert saved["task"] == task and saved["inputs"] == j["body"]["refs"]
    assert saved["result"] == dict(answer, sources=refs) and saved["tokens"] == 12
    assert saved["validation"] == "VALID" and not saved["test"]
    assert calls == ["reserve", "post"] and len(queue) == 1
    assert "PRIVATE" not in enc(saved)


@pytest.mark.parametrize(
    "change",
    [
        "paused",
        "stale",
        "meta",
        "local",
        "revoked",
        "missing",
        "expired",
        "new-source",
        "second",
        "profile",
        "task",
        "forged",
        "retracted",
        "secret",
    ],
)
def test_recheck_before_reservation(fake, change):
    records, queue, calls = fake
    j = enqueue(fake, "Gegenprüfung", "news", "n", True)
    n = records["news", "n"]
    src = records["sources", "srcn"]
    if change == "paused":
        src["state"] = "PAUSED"
    if change == "stale":
        n["version"] += 1
    if change == "meta":
        n["body"]["license"] = "META"
    if change == "local":
        n["body"]["license"] = "LOCAL"
    if change == "revoked":
        src["body"]["license"] = "LOCAL"
    if change == "missing":
        records.pop(("sources", "srcn"))
    if change == "expired":
        n["body"]["published"] = (now() - timedelta(hours=25)).isoformat()
    if change == "new-source":
        src["version"] += 1
    if change == "second":
        records["news", "x"]["body"]["license"] = "META"
    if change == "profile":
        records["models", "m"]["version"] += 1
    if change == "task":
        j["body"]["task"] = "Bericht"
    if change == "forged":
        j["body"]["text"] = "Injected"
    if change == "retracted":
        n["state"] = "RETRACTED"
    if change == "secret":
        n["body"]["text"] = "token=PRIVATE"
    with pytest.raises(Problem):
        tasks.handle(None, A, j, None)
    assert not calls


@pytest.mark.parametrize(("task", "kind", "key", "answer"), CASES)
def test_invalid_responses(fake, task, kind, key, answer):
    records, _, _ = fake
    j = enqueue(fake, task, kind, key)
    p, item = paper_models.restore(None, A, records["models", "m"], j["body"])
    refs = [i["reference"] for i in item["inputs"]]

    def respond(request):
        return httpx.Response(200, json=dict(message=dict(content=enc(result)), eval_count=5))

    with httpx.Client(transport=httpx.MockTransport(respond)) as c:
        for result in [
            dict(answer, sources=["wrong"]),
            dict(answer, sources=refs, order="BUY"),
            dict(sources=refs),
            dict(answer, sources=refs, **{"extra": True}),
        ]:
            with pytest.raises(Problem):
                model(p, item, c)


@pytest.mark.parametrize("task,kind,key", [(t, k, i) for t, k, i, _ in CASES[4:]])
def test_internal_default_deny(fake, task, kind, key):
    with pytest.raises(Problem):
        enqueue(fake, task, kind, key, True)
    with pytest.raises(Problem):
        enqueue(fake, task, "news", "n")
    fake[0][kind, key]["state"] = "FAILED"
    with pytest.raises(Problem):
        enqueue(fake, task, kind, key)
    assert not fake[1]


@pytest.mark.parametrize("role", ["operator", "reader"])
def test_no_role_expansion(fake, role):
    with pytest.raises(Problem):
        action(None, A, dict(role=role), "backtests/b/analyse", dict(profile="m"), "POST")
    assert not fake[1]


@pytest.mark.parametrize("mode", ["LIVE", "TESTNET"])
def test_no_external_routes(fake, mode):
    with pytest.raises(Problem):
        action(
            None,
            dict(A, mode=mode),
            dict(role="owner", mfa_at=now()),
            "reports/2001-12-30/analyse",
            dict(profile="m"),
            "POST",
        )
    assert not fake[1]


@pytest.mark.parametrize(
    "invalid",
    [dict(model="unknown"), dict(price=None), dict(price=0), dict(price=".00000049"), dict(cloud=False)],
)
def test_invalid_prices(invalid):
    p = profile(cloud=True).model_copy(update=invalid)
    with pytest.raises(Problem):
        paper_budget.estimate(p)


@pytest.mark.parametrize("bad", ["NaN", "-1", "Infinity", "bad", None, True, []])
@pytest.mark.parametrize("field", ["actual", "estimate"])
def test_bad_history(field, bad):
    body = dict(task="Bericht", provider="OpenAI", estimate="1", actual="1")
    body[field] = bad
    with pytest.raises(Problem):
        paper_budget.charge(dict(body=body, state="DONE"))


def test_conservative_price():
    assert paper_budget.estimate(profile(cloud=True, price=".0000005")) == D(".0000005") * (
        4 * 4096 + 8192 + 512
    )
    assert paper_budget.estimate(profile()) == 0
    for estimate, actual in [("8", "1"), ("1", "8")]:
        body = dict(task="Bericht", provider="OpenAI", estimate=estimate, actual=actual)
        assert paper_budget.charge(dict(body=body, state="DONE")) == 8


@pytest.mark.parametrize(
    "reason", ["refusal", "truncated", "tokens", "tools", "schema", "negative", "duplicate"]
)
def test_paid_validation_failure(fake, monkeypatch, reason):
    records, queue, calls = fake
    j = enqueue(fake, "Klassifikation", "news", "n", True)

    def reply(self, url, **kw):
        response = dict(summary="OK", confidence=0.7, direction="UP", sources=["news/n.3"])
        part = dict(type="output_text", text=enc(response))
        body = dict(
            status="completed", output=[dict(type="message", content=[part])], usage=dict(total_tokens=7)
        )
        if reason == "refusal":
            part["type"] = "refusal"
        if reason == "truncated":
            body["status"] = "incomplete"
        if reason == "tokens":
            body["usage"]["total_tokens"] = True
        if reason == "negative":
            body["usage"]["total_tokens"] = -1
        if reason == "tools":
            body["output"].append(dict(type="function_call"))
        if reason == "schema":
            part["text"] = enc(dict(response, order=dict(side="BUY")))
        if reason == "duplicate":
            body["output"][0]["content"].append(part)
        return httpx.Response(200, request=httpx.Request("POST", url), json=body)

    monkeypatch.setattr(httpx.Client, "post", reply)
    with pytest.raises(Problem):
        tasks.handle(None, A, j, None)
    assert not any(k == "model-runs" for k, _ in records) and calls == ["reserve"] and len(queue) == 1


def test_recheck_after_lock(fake, monkeypatch):
    j = enqueue(fake, "Übersetzung", "news", "n", True)

    def revoke(*args):
        fake[0]["sources", "srcn"]["state"] = "PAUSED"
        return {}

    monkeypatch.setattr(tasks, "budget", revoke)
    monkeypatch.setattr(tasks, "read_connection", lambda *args: pytest.fail("No access after revocation"))
    with pytest.raises(Problem, match="Quelle"):
        tasks.handle(None, A, j, None)


def test_duplicate_counter_and_cloud_alias(fake):
    fake[0]["news", "x"]["body"]["source"] = "srcn"
    with pytest.raises(Problem):
        enqueue(fake, "Gegenprüfung", "news", "n")
    with pytest.raises(Problem):
        paper_models.check_profile(row("m", **profile(model="remote:cloud").model_dump()))
    with pytest.raises(Problem):
        paper_models.check_profile(row("m", **profile(task="unbekannt").model_dump()))
    assert not fake[1]


def test_task_specific_rejections(fake):
    for task, answer in [
        ("Entitäten", dict(entities=["Not in this article"])),
        ("Übersetzung", dict(translation="Translated", target="en")),
        ("Klassifikation", dict(summary=" ", direction="UP", confidence="1")),
    ]:
        j = enqueue(fake, task, "news", "n")
        p, item = paper_models.restore(None, A, fake[0]["models", "m"], j["body"])
        body = dict(message=dict(content=enc(dict(answer, sources=["news/n.3"]))), eval_count=5)
        with httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=body))) as client:
            with pytest.raises(Problem):
                model(p, item, client)


@pytest.mark.parametrize("task,kind,key", [(t, k, i) for t, k, i, _ in CASES[4:]])
def test_stale_internal_data(fake, task, kind, key):
    j = enqueue(fake, task, kind, key)
    fake[0][kind, key]["version"] += 1
    with pytest.raises(Problem):
        tasks.handle(None, A, j, None)
    assert not fake[2]


@pytest.mark.parametrize("mode", ["LIVE", "TESTNET"])
def test_legacy_reservations_stay_scoped(monkeypatch, mode):
    from app.modules.research import research

    monkeypatch.setattr(research, "docs", lambda *args: [])
    monkeypatch.setattr(research, "put", lambda c, a, kind, key, data, state: data)
    monkeypatch.setattr(paper_budget, "reserve", lambda *args: pytest.fail("PAPER-only"))
    p = profile(cloud=True, price=".02", context=900, output=100, model="legacy")
    assert research.budget(None, dict(A, mode=mode), p, "old")["estimate"] == 20


def test_analysis_forms():
    from app.web.routers.pages import templates

    template = templates.env.from_string("""
    {% from 'partials/forms.html' import open,select with context %}
    {% from 'partials/modal.html' import dialog with context %}
    {% include page ~ '/partials/row_actions.html' %}""")
    for page, kind in [("news", "news"), ("research", "hypotheses"), ("backtesting", "backtests")]:
        data = dict(
            page=page,
            id="n",
            r=dict(state="ACTIVE", status="DONE", task="replay", result=dict(state="DONE")),
            profiles=dict(m="Test"),
            u=dict(role="owner"),
        )
        html = template.render(a=A, **data)
        assert f'data-path="{kind}/n/analyse"' in html
        assert ('name="counter"' in html) == (page == "news")
        legacy = template.render(a=dict(A, mode="LIVE"), **data)
        assert 'name="counter"' not in legacy
        if page != "news":
            assert "/analyse" not in legacy


@pytest.fixture
def cloud_review(fake, monkeypatch):
    records, queue, calls = fake
    records["backtests", "b"]["body"]["events"] = []
    records["backtests", "b"]["body"]["variants"][0]["retrospective"] = False

    def write(c, a, kind, key, body, state, version):
        assert a == A and kind == "releases" and key.startswith("paper-cloud-")
        previous = records.get((kind, key))
        assert version == (previous or {}).get("version")
        records[kind, key] = dict(id=key, state=state, body=json.loads(enc(body)), version=(version or 0) + 1)
        return records[kind, key]

    monkeypatch.setattr(paper_cloud, "put", write)
    monkeypatch.setattr(paper_cloud, "one", lambda *args, **kw: {"id": "mock"})
    monkeypatch.setattr(paper_cloud, "sql", lambda *args, **kw: None)
    return dict(name="reviewer", role="owner", mfa_at=now())


def decision(fake, user, task="Bericht", kind="reports", key=DAY):
    records, _, _ = fake
    records["models", "m"]["body"] = profile(task, True).model_dump()
    result = paper_cloud.preview(None, A, user, kind, key, "m")
    assert "PRIVATE" not in enc(result)
    return dict(
        kind=kind,
        key=key,
        profile="m",
        version=result["version"],
        fingerprint=result["scope"]["fingerprint"],
        data_class="CLOUD",
        source_rights="OWNED",
        provider="OpenAI",
        task=task,
        rights_ref="QA-001",
    )


def grant(user, data):
    return action(None, A, user, "paper-cloud/grant", data, "POST")


@pytest.mark.parametrize(("task", "kind", "key", "answer"), CASES[4:])
def test_approved_projection(fake, cloud_review, monkeypatch, task, kind, key, answer):
    records, queue, calls = fake
    data = decision(fake, cloud_review, task, kind, key)
    approval = grant(cloud_review, data)
    assert not queue and not calls and approval["version"] == 1
    stored = records["releases", approval["id"]]["body"]
    assert stored["actor"] == cloud_review["name"] and "PRIVATE" not in enc(stored)
    j = enqueue(fake, task, kind, key, True)
    assert "rights_ref" not in enc(j) and "PRIVATE" not in enc(j)

    def reply(self, url, **kw):
        assert calls == ["reserve"] and url == "https://api.openai.com/v1/responses"
        calls.append("OpenAI")
        raw = enc(kw["json"])
        assert all(x not in raw for x in ("PRIVATE", "QA-001", "paper-cloud-", "tools", "reviewer"))
        assert kw["json"]["store"] is False
        part = dict(type="output_text", text=enc(dict(answer, sources=[f"{kind}/{key}.3"])))
        body = dict(status="completed", usage=dict(total_tokens=9), output=[dict(content=[part])])
        return httpx.Response(200, request=httpx.Request("POST", url), json=body)

    monkeypatch.setattr(httpx.Client, "post", reply)
    run = tasks.handle(None, A, j, None)["body"]
    assert run["inputs"][0]["grant"] == dict(id=approval["id"], version=1, fingerprint=data["fingerprint"])
    assert calls == ["reserve", "OpenAI"] and len(queue) == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("data_class", "LOCAL"),
        ("source_rights", "UNKNOWN"),
        ("rights_ref", ""),
        ("provider", "Ollama"),
        ("task", "Hypothesen"),
        ("fingerprint", "a" * 64),
        ("version", True),
        ("profile", "other"),
        ("data_class", None),
        ("override", True),
    ],
)
def test_invalid_decision(fake, cloud_review, field, value):
    request = decision(fake, cloud_review)
    if value is None:
        request.pop(field)
    else:
        request[field] = value
    with pytest.raises(Problem):
        grant(cloud_review, request)
    assert not any(k == "releases" for k, _ in fake[0])


def test_owner_and_step_up_required(fake, cloud_review):
    request = decision(fake, cloud_review)
    for user in (
        dict(cloud_review, role="operator"),
        dict(cloud_review, role="reader"),
        dict(cloud_review, mfa_at=now() - timedelta(minutes=6)),
    ):
        with pytest.raises(Problem):
            grant(user, request)
    for mode in ("TESTNET", "LIVE"):
        with pytest.raises(Problem):
            action(None, dict(A, mode=mode), cloud_review, "paper-cloud/grant", request, "POST")
    with pytest.raises(Problem):
        paper_cloud.preview(None, A, dict(cloud_review, role="operator"), "reports", DAY, "m")
    assert not any(k == "releases" for k, _ in fake[0])


@pytest.mark.parametrize(
    "mutation",
    [
        "expired",
        "actor",
        "rights",
        "class",
        "input",
        "revision",
        "prompt",
        "profile",
        "tampered",
        "unlicensed",
        "missing",
        "state",
        "model",
        "target",
        "foreign",
        "revoke",
    ],
)
def test_revalidate_scope(fake, cloud_review, mutation):
    records, _, calls = fake
    approved = grant(cloud_review, decision(fake, cloud_review))
    j = enqueue(fake, "Bericht", "reports", DAY, True)
    release = records["releases", approved["id"]]
    document = records["reports", DAY]
    cfg = records["models", "m"]
    if mutation == "expired":
        release["body"].update(
            granted_at=(now() - timedelta(days=2)).isoformat(),
            expires=(now() - timedelta(days=1)).isoformat(),
        )
    elif mutation == "actor":
        release["body"].pop("actor")
    elif mutation == "rights":
        release["body"]["source_rights"] = "LOCAL"
    elif mutation == "class":
        release["body"]["data_class"] = "LOCAL"
    elif mutation == "input":
        document["body"]["net"] = "100"
    elif mutation == "revision":
        document["version"] += 1
    elif mutation == "prompt":
        cfg["body"]["prompt"] = "Changed"
    elif mutation == "profile":
        cfg["version"] += 1
    elif mutation == "tampered":
        j["body"]["refs"][0]["grant"]["version"] = True
    elif mutation == "unlicensed":
        document["body"]["license"] = "LOCAL"
    elif mutation == "missing":
        del records["releases", approved["id"]]
    elif mutation == "state":
        document["state"] = "DRAFT"
    elif mutation == "model":
        cfg["body"]["model"] = "other"
    elif mutation == "target":
        cfg["body"]["provider"] = "Ollama"
    elif mutation == "foreign":
        release["body"]["account"] = "other"
    else:
        action(None, A, cloud_review, "paper-cloud/revoke", dict(id=approved["id"], version=1), "POST")
    with pytest.raises(Problem):
        tasks.handle(None, A, j, None)
    assert not calls


def test_revoke_and_regrant_never_revives_queued_job(fake, cloud_review):
    request = decision(fake, cloud_review)
    saved = grant(cloud_review, request)
    j = enqueue(fake, "Bericht", "reports", DAY, True)
    rev = dict(id=saved["id"], version=1)
    action(None, A, cloud_review, "paper-cloud/revoke", rev, "POST")
    with pytest.raises(Problem):
        grant(cloud_review, request)
    with pytest.raises(Problem):
        enqueue(fake, "Bericht", "reports", DAY, True)
    assert grant(cloud_review, decision(fake, cloud_review))["version"] == 3
    with pytest.raises(Problem):
        action(None, A, cloud_review, "paper-cloud/revoke", rev, "POST")
    with pytest.raises(Problem):
        tasks.handle(None, A, j, None)
    assert not fake[2]


@pytest.mark.parametrize(
    "changes",
    [
        dict(license="META"),
        dict(data_class="LOCAL"),
        dict(source_rights="UNKNOWN"),
        dict(sources=["external"]),
        dict(nested={"source_refs": ["n.1"]}),
    ],
)
def test_unresolved_provenance(fake, cloud_review, changes):
    fake[0]["hypotheses", "h"]["body"].update(changes)
    with pytest.raises(Problem):
        decision(fake, cloud_review, "Hypothesen", "hypotheses", "h")
    fake[0]["backtests", "b"]["body"]["events"] = [{"id": "n"}]
    with pytest.raises(Problem):
        decision(fake, cloud_review, "Testauswertung", "backtests", "b")


def test_no_stale_preview(fake, cloud_review):
    request = decision(fake, cloud_review)
    fake[0]["reports", DAY]["body"]["economic"] = "1"
    with pytest.raises(Problem, match="Projektion"):
        grant(cloud_review, request)


def test_cloud_preview_status_and_scope(fake, cloud_review):
    records, _, _ = fake
    req = decision(fake, cloud_review)

    def status():
        return paper_cloud.preview(None, A, cloud_review, "reports", DAY, "m")["state"]

    assert status() == "BLOCKED"
    saved = grant(cloud_review, req)
    assert status() == "CLOUD_GRANTED"
    other = "2001-12-29"
    records["reports", other] = row(other, "CLOSED", **dict(records["reports", DAY]["body"], day=other))
    with pytest.raises(Problem):
        enqueue(fake, "Bericht", "reports", other, True)
    records["reports", DAY]["version"] += 1
    assert status() == "BLOCKED"
    records["models", "m"]["state"] = "PAUSED"
    result = action(None, A, cloud_review, "paper-cloud/revoke", dict(id=saved["id"], version=1), "POST")
    assert result["state"] == "CLOUD_REVOKED"


def test_grant_modal():
    from app.web.routers.pages import templates

    template = templates.env.from_string("""
    {% from 'partials/forms.html' import open, select with context %}
    {% from 'partials/modal.html' import dialog with context %}
    {% include 'partials/paper_analysis.html' %}""")
    html = template.render(
        a=A, id=DAY, kind="reports", label="Test", profiles={"m": "Cloud"}, cloud_profiles={"m": "Cloud"}
    )
    assert 'data-path="paper-cloud/grant"' in html and "fieldset disabled" in html
    assert 'name="source_rights"' in html and 'name="data_class"' in html and "checked" not in html
    assert 'name="rights_ref"' in html and "selected disabled" in html
