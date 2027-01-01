import json
from decimal import Decimal

import httpx
import pytest

from app.core.db import Problem, doc, docs, engine, job, now, put, sql
from app.modules.research.research import Profile, Source
from app.modules.trading.book import book
from app.web.actions import action
from app.workers.tasks import work


def test_feed_backlog(db, monkeypatch):
    from datetime import timedelta

    from app.core.db import job, sql
    from app.modules.research.quality import analyse

    stamp = (now() - timedelta(days=2)).isoformat()
    items = [dict(text="historisch", published=stamp, external=str(i)) for i in range(103)]
    monkeypatch.setattr("app.workers.tasks.fetch", lambda *args: (items, 60, "new-etag"))
    monkeypatch.setattr("app.workers.tasks.secret", lambda k: "host")
    with engine().connect() as c:
        with c.begin():
            put(
                c,
                db,
                "sources",
                "s",
                Source(name="Feed", category="Krypto", url="https://example.org", type="JSON").model_dump(),
            )
            put(c, db, "models", "m", {}, "ACTIVE")
            for _ in range(2):
                job(c, db, "feed", dict(id="s"))
        assert work(c, "news")
        with c.begin():
            first = doc(c, db, "fetch", "s")
            assert (
                first["state"] == "CATCHING_UP"
                and first["body"]["backlog"] == 3
                and not first["body"]["cursor"]
            )
        assert work(c, "news")
        second = doc(c, db, "fetch", "s")
        assert second["state"] == "DONE" and second["body"]["cursor"] == "new-etag"
        rows = docs(c, db, "news")
        assert len(rows) == 103 and all(r["state"] == "EXPIRED" for r in rows)
        with pytest.raises(Problem):
            analyse(c, db, rows[0]["id"], "m")
        assert not sql(c, "select 1 from jobs where task='model'").scalar()


def test_fetch_window(db, monkeypatch):
    monkeypatch.setattr(
        "app.modules.research.research.safe_url", lambda url, hosts: ("example.org", "192.0.2.1")
    )
    monkeypatch.setattr("app.workers.tasks.secret", lambda k: "example.org")
    monkeypatch.setattr(
        httpx.Client,
        "_transport_for_url",
        lambda self, url: httpx.MockTransport(
            lambda req: (
                httpx.Response(429, headers={"Retry-After": "120"})
                if req.url.path == "/a"
                else httpx.Response(304)
            )
        ),
    )
    with engine().connect() as c:
        with c.begin():
            for sid in ["a", "b"]:
                put(
                    c,
                    db,
                    "sources",
                    sid,
                    Source(
                        type="RSS", category="Krypto", name=sid, url="https://example.org/" + sid
                    ).model_dump(),
                )
                job(c, db, "feed", dict(id=sid))
            sql(c, "set role news")
        assert work(c, "news") and work(c, "news")
        a = doc(c, db, "fetch", "a")
        b = doc(c, db, "fetch", "b")
        assert a["state"] == "RATE_LIMIT" and a["body"]["errors"] == 1 and not a["body"]["success"]
        from datetime import datetime

        assert (datetime.fromisoformat(a["body"]["next"]) - now()).total_seconds() > 115
        assert b["state"] == "DONE" and b["body"]["success"] and b["body"]["errors"] == 0
        c.detach()


def test_model_worker(db, monkeypatch):
    reply = dict(summary="Neutral", direction="UNKNOWN", confidence=0, sources=["synthetic"])
    monkeypatch.setattr(
        httpx.Client,
        "post",
        lambda self, url, **kwargs: httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": json.dumps(reply)}, "eval_count": 17},
        ),
    )
    with engine().connect() as c:
        with c.begin():
            profile = Profile(name="Bericht", task="Bericht", model="v1", provider="Ollama")
            put(c, db, "models", "test", profile.model_dump(), "DRAFT")
            job(c, db, "model", dict(id="test", test=True))
            sql(c, "set role gateway")
        assert work(c, "gateway")
        row = docs(c, db, "model-runs")[0]["body"]
        assert row["profile"]["body"]["revision"] == "v1" and row["tokens"] == 17
        assert docs(c, db, "costs")[0]["state"] == "DONE"
        c.detach()
    with engine().begin() as c:
        result = action(
            c, db, dict(role="owner", mfa_at=now()), "models/test", dict(version=1, state="ACTIVE"), "PATCH"
        )
        assert result["state"] == "ACTIVE"


def test_cash_evidence(db):
    from pydantic import ValidationError

    from app.core.db import account, one
    from app.integrations.broker import reconcile
    from app.modules.trading.book import snapshot

    class External:
        mode = "TESTNET"

        def call(self, *args):
            return {"uid": "test"}

        def balances(self):
            return [dict(asset="USDT", free=10100, locked=0)]

        def opened(self):
            return []

    remote = External()
    with engine().begin() as c:
        assert not reconcile(c, remote)
        a = account(c)
        row = one(c, "select id from events where kind='reconciliation.failed'")
        data = dict(asset="USDT", delta=100, reason="Kontoeinzahlung", confirm=a["id"], discrepancy=row["id"])
        user = dict(role="owner", mfa_at=now(), name="Owner")
        with pytest.raises(ValidationError):
            action(c, a, user, "discrepancies/cash", data, "POST")
        assert snapshot(c, a)["cash"] == 10000
        data["document"] = "deposit-1"
        with pytest.raises(Problem, match="Betrag"):
            action(c, a, user, "discrepancies/cash", dict(data, delta=101), "POST")
        action(c, a, user, "discrepancies/cash", data, "POST")
    with engine().connect() as c:
        with c.begin():
            sql(c, "set role execution")
        assert work(c, "execution", remote)
        assert snapshot(c, account(c))["cash"] == 10100 and account(c)["hard"] and account(c)["sync"]
        assert one(c, "select actor from events where kind='correction.booked'")["actor"] == "Owner"
        c.detach()


def test_alarm_delivery(monkeypatch):
    from types import SimpleNamespace

    from scripts import heartbeat

    calls = []
    ticks = iter(range(0, 151, 9))

    def fail(*args, **kwargs):
        raise httpx.ConnectError("outage")

    def deliver(url, **kwargs):
        calls.append(url)
        return httpx.Response(200, request=httpx.Request("POST", url))

    monkeypatch.setattr(
        heartbeat, "time", SimpleNamespace(monotonic=lambda: next(ticks), sleep=lambda n: None)
    )
    monkeypatch.setattr(httpx, "get", fail)
    monkeypatch.setattr(httpx, "post", deliver)
    monkeypatch.setenv("SECONDARY_WEBHOOK", "https://secondary.invalid")
    with pytest.raises(StopIteration):
        heartbeat.monitor("https://offline.invalid", True, fail)
    assert calls == ["https://secondary.invalid"]


def test_circuit(db, monkeypatch):
    called = []

    def offline(*args, **kwargs):
        called.append(1)
        raise httpx.ConnectError("unavailable")

    monkeypatch.setattr(httpx.Client, "post", offline)
    with engine().connect() as c:
        c.detach()
        with c.begin():
            profile = Profile(name="Bericht", task="Bericht", model="v1", provider="Ollama")
            put(c, db, "models", "test", profile.model_dump(), "DRAFT")
            job(c, db, "model", dict(id="test", test=True))
            sql(c, "set role gateway")
        for _ in range(4):
            with c.begin():
                sql(c, "update jobs set lease=now()")
            assert work(c, "gateway")
        assert len(called) == 3 and not work(c, "gateway")
        assert doc(c, db, "model-health", "test")["state"] == "OPEN"
        assert sql(c, "select status from jobs where task='model'").scalar() == "FAILED"


def test_bot_compatibility(db):
    with engine().begin() as c:
        user = dict(role="owner", mfa_at=now())
        book(c, db, "position", "BTC", Decimal("1"), "fill", "b")
        paused = action(c, db, user, "bots/b/actions", dict(action="pause"), "POST")
        with pytest.raises(Problem, match="Bestehende Position"):
            action(c, db, user, "bots/b", dict(version=paused["version"], symbol="ETHUSDT"), "PATCH")
        assert doc(c, db, "bots", "b")["body"]["symbol"] == "BTCUSDT"
        current = action(c, db, user, "bots/b", dict(version=paused["version"], budget=125), "PATCH")
        restored = action(
            c,
            db,
            user,
            "bots/b/actions",
            dict(version=current["version"], prior=1, action="rollback", reason="Sicherer Rückwechsel"),
            "POST",
        )
        assert (
            restored["state"] == "PAUSED"
            and restored["version"] > current["version"]
            and restored["body"]["budget"] == "4000"
        )
        assert sql(c, "select sum(amount) from ledger where ref='position'").scalar() == 1
        r = action(
            c, db, user, "strategies", dict(name="Basis", strategy="trend", rollback="Entwurf"), "POST"
        )
        second = action(c, db, user, "strategies/" + r["id"], dict(version=1, name="Neu"), "PATCH")
        assert second["body"]["previous"] == 1 and second["body"]["changes"]["name"] == ["Basis", "Neu"]
