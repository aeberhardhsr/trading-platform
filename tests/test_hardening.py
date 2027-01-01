from datetime import timedelta
from decimal import Decimal as D

import httpx
import pytest
from conftest import intent

from app.core.db import Problem, account, doc, docs, engine, now, one, put, sql
from app.core.domain import Bot
from app.integrations.broker import Binance, reconcile, tick
from app.integrations.market import quote
from app.modules.research.research import Profile, Source, fetch, model, replay
from app.modules.trading.book import book, pause, prepare, reserve, snapshot, update_order
from app.web.actions import action


@pytest.mark.parametrize("term,expected", [("FOK", 0), ("IOC", 4)])
def test_validity(db, term, expected):
    from app.integrations.broker import execute

    with engine().connect() as c:
        with c.begin():
            bot = doc(c, db, "bots", "b")
            put(c, db, "bots", "b", dict(bot["body"], time_in_force=term), "RUNNING", 1)
            data = one(c, "select body from markets")["body"]
            quote(c, "BTCUSDT", dict(data, liquidity="10"))
            assert not reserve(c, dict(intent(db, "invalid"), versions={"b": 2}, timeInForce="BAD"))
            oid = reserve(c, dict(intent(db), versions={"b": 2}))["id"]
        from conftest import FillBroker

        execute(c, oid, 0, FillBroker(expected))
        o = one(c, "select * from orders where id=:i", i=oid)
        assert o["state"] == "FINAL" and o["filled"] == expected and not o["reserved"]


def test_group_loss(db):
    from app.modules.trading.book import limits

    with engine().begin() as c:
        rule = doc(c, db, "risk-groups", "safe")
        put(c, db, "risk-groups", "safe", dict(rule["body"], loss="10"), "ACTIVE", 1)
        oid = reserve(c, intent(db))["id"]
        assert prepare(c, oid, 0)
        update_order(c, oid, "FILLED", [dict(id=1, qty=10, price=10, asset="USDT", fee=0)], 10)
        data = one(c, "select body from markets")["body"]
        quote(c, "BTCUSDT", dict(data, bid="9", ask="9"))
        observed = limits(c, db, snapshot(c, db))["groups"]["safe"]
        assert observed["loss"] == 10 and observed["turnover"] == 100 and observed["positions"] == 1
        assert observed["risk"] > 0 and account(c)["hard"]
        book(c, db, "deposit", "USDT", D(1000), "flow", other="external")
        assert limits(c, account(c), snapshot(c, db))["groups"]["safe"]["loss"] == 10
        assert account(c)["hard"]


def test_decision_context(db):
    with engine().begin() as c:
        assert not reserve(c, dict(intent(db), price=1000))
        e = one(c, "select body from events where kind='risk.decision.recorded'")["body"]
        assert e["decision"] == "REJECT" and e["reason"] and e["version"] == db["version"]
        assert D(e["limits"]["cap"]) == 8000 and D(e["measured"]["available"]) > 0
        assert D(e["quote"]["body"]["ask"]) == 10
        assert not one(c, "select id from orders")


def test_halt(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        sql(c, "set local role market")
        data = one(c, "select body from markets")["body"]
        quote(c, "BTCUSDT", dict(data, status="HALT", revision="halt"))
        assert account(c)["hard"] and not snapshot(c, db)["reserved"]
        assert one(c, "select * from events where kind='market.halted'")["body"]["orders"] == [oid]
        assert docs(c, db, "alerts")


def test_fees_split(db):
    with engine().begin() as c:
        b = doc(c, db, "bots", "b")
        put(c, db, "bots", "c", dict(b["body"], name="Second"), "RUNNING")
        o = reserve(c, dict(intent(db), versions={"b": 1, "c": 1}, parts={"b": 3, "c": 7}))
        assert prepare(c, o["id"], 0)
        update_order(c, o["id"], "PARTIAL", [dict(id=1, qty=4, price="10", fee=".01", asset="USDT")], 4)
        rows = sql(c, "select owner,kind,amount from ledger where kind in ('fee','fill')").all()
        assert sum(q for b, k, q in rows if k == "fee") == D("-.01")
        assert sum(q for b, k, q in rows if k == "fill") == 4
        assert ("b", "fee", D("-.003")) in rows
        assert sum(snapshot(c, db)["values"].values()) == 40


def test_standalone(db):
    with engine().connect() as c:
        with c.begin():
            o = reserve(c, intent(db))
            prepare(c, o["id"], 0)
            update_order(c, o["id"], "PARTIAL", [dict(id=1, qty=4, price="10", fee=0, asset="USDT")], 4)
            sql(c, "set role execution")
        tick(c, 0)
        assert snapshot(c, db)["invested"] == 40 and snapshot(c, db)["orders"][0]["state"] == "PARTIAL"
        c.detach()


def test_manual_stop(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        pause(c, db, "Einstiege aus")
        assert not prepare(c, oid, 0) and one(c, "select state from orders")["state"] == "VOID"


def test_group_pause(db):
    with engine().begin() as c:
        put(c, db, "phase", "BTCUSDT15m", dict(phase="VOLATILE", changed=now()))
        user = dict(role="owner", mfa_at=now())
        simulated = action(c, db, user, "risk-groups/safe/preview", dict(version=1, state="PAUSED"), "POST")
        assert simulated["blocked"] == ["Test"] and doc(c, db, "risk-groups", "safe")["state"] == "ACTIVE"
        action(c, db, user, "risk-groups/safe", dict(version=1, state="PAUSED"), "PATCH")
        put(
            c,
            db,
            "phase",
            "BTCUSDT15m",
            dict(phase="NORMAL", changed=now() - timedelta(hours=1)),
            "ACTIVE",
            1,
        )
        assert not reserve(c, intent(account(c))) and doc(c, db, "risk-groups", "safe")["state"] == "PAUSED"


def test_foreign(db):
    class Broker:
        mode = "TESTNET"

        def call(self, *args):
            return {"uid": "test"}

        def opened(self):
            return [{"clientOrderId": "foreign"}]

        def balances(self):
            return [{"asset": "USDT", "free": 10100, "locked": 0}]

    with engine().begin() as c:
        assert not reconcile(c, Broker())
        assert account(c)["hard"] and not account(c)["sync"]
        assert snapshot(c, db)["cash"] == 10000
        body = one(c, "select body from events where kind='reconciliation.failed'")["body"]
        assert body["gaps"][0]["foreign"] == "foreign" and body["gaps"][1]["asset"] == "USDT"


def test_rate_limit(monkeypatch):
    monkeypatch.setattr(Binance, "windows", {})
    seen = []

    def response(r):
        seen.append(r.method)
        return httpx.Response(429, headers={"Retry-After": "30"})

    client = httpx.Client(transport=httpx.MockTransport(response))
    b = Binance("LIVE", "synthetic", "synthetic", client)
    for _ in range(2):
        with pytest.raises(Problem):
            b.call("POST", "order")
    other = Binance("LIVE", "different", "synthetic", client)
    with pytest.raises(Problem, match="Wartezeit"):
        other.call("POST", "order")
    assert seen == ["POST"]
    other.window.blocked = 0
    other.window.weight = 5600
    with pytest.raises(Problem, match="Reserve"):
        b.call("POST", "order", type="LIMIT")
    with pytest.raises(Problem, match="Börsenantwort"):
        other.call("POST", "order", type="STOP_LOSS_LIMIT")
    assert seen == ["POST", "POST"]


def test_schema_errors():
    p = Profile(name="x", task="Bericht", model="local", provider="Ollama")
    item = dict(id="x", text="Nachricht", license="LOCAL")
    for answer, match in [
        ({"done_reason": "length"}, "abgeschnitten"),
        ({"message": {"content": '{"bogus":1}'}}, "Antwortschema"),
    ]:
        with (
            httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=answer))) as c,
            pytest.raises(Problem, match=match),
        ):
            model(p, item, c)


def test_model_profiles(db):
    with engine().begin() as c:
        user = dict(role="owner", mfa_at=now())
        cfg = dict(name="Test", model="v1", task="Bericht", provider="Ollama")
        p = action(c, db, user, "models", cfg, "POST")
        q = action(c, db, user, "models", dict(cfg, task="Klassifikation"), "POST")
        with pytest.raises(Problem, match="erfolgreich"):
            action(c, db, user, "models/" + p["id"], dict(version=1, state="ACTIVE"), "PATCH")
        action(c, db, user, "models/" + p["id"], dict(version=1, model="v2"), "PATCH")
        assert doc(c, db, "models", q["id"])["body"]["model"] == "v1"


def test_source_lifecycle(db, monkeypatch):
    monkeypatch.setattr(
        "app.modules.research.research.safe_url", lambda u, h: ("synthetic.example", "192.0.2.1")
    )
    with engine().begin() as c:
        for kind in ["RSS", "Atom", "JSON"]:
            user = dict(role="owner", mfa_at=now())
            s = Source(name=kind, type=kind, category="Krypto", url="https://synthetic.example/")
            r = action(c, db, user, "sources", s.model_dump(), "POST")
            with httpx.Client(
                transport=httpx.MockTransport(lambda r: httpx.Response(429, headers={"Retry-After": "123"}))
            ) as client:
                assert fetch(s, client, [])[1] == 123
            assert action(c, db, user, "sources/" + r["id"] + "/test", {}, "POST")["id"]
            for state in ["ACTIVE", "PAUSED", "ARCHIVED"]:
                r = action(
                    c, db, user, "sources/" + r["id"], dict(version=r["version"], state=state), "PATCH"
                )
                assert r["state"] == state


def test_missing_valuation(db):
    with engine().begin() as c:
        book(c, db, "m", "XYZ", D(1), "fill", "b")
        s = snapshot(c, db)
        assert s["equity"] is None and s["net"] is None and s["missing"] == ["XYZ"]
        assert not reserve(c, intent(db))


def test_latency():
    b = Bot(name="Grid", group="safe", symbol="BTCUSDT", strategy="grid", stop=".05", budget=500)
    bars = [dict(stamp=i, body=dict(close="100", ask="99", bid="98", volume=1)) for i in range(23)]
    params = dict(latency_bars=2, slippage=".01", cancel_after=1)
    r = replay(b, bars, D(1000), D(".001"), execution=params)
    assert not r["decisions"][0]["fills"] and r["decisions"][1]["fills"][0]["price"] == D("99.99")
    assert r["cancellations"][0]["rest"] > 0
    bars[21]["body"]["status"] = "HALT"
    halted = replay(b, bars, D(1000), D(".001"), execution=params)
    assert not halted["decisions"][1]["fills"] and halted["held"] == 0
    bars[21]["body"]["status"] = "TRADING"
    assert replay(b, bars, D(1000), D(".001"), execution=dict(params, slippage=".02"))["held"] == 0


def test_replay_microstructure():
    b = Bot(name="Grid", group="safe", symbol="BTCUSDT", strategy="grid", stop=".05", budget=500)
    bars = [
        dict(stamp=i, body=dict(close="100", ask="100", bid="99", volume="0", high="111", low="90"))
        for i in range(21)
    ]
    a = replay(b, bars, D(1000), D(".001"))
    assert a["ambiguous"] == 1 and a["held"] == 0
    bars[-1]["body"]["volume"] = "1"
    r = replay(b, bars, D(1000), D(".001"))
    assert (
        r["held"] == 1 and r["cash"] == D("899.9") and r["decisions"][0]["settled"] > r["decisions"][0]["at"]
    )


def test_market_filter(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        data = one(c, "select body from markets")["body"]
        quote(c, "BTCUSDT", dict(data, revision="two", minQty="20"))
        assert not prepare(c, oid, 0) and snapshot(c, db)["reserved"] == 0
