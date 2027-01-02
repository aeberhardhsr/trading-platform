import secrets

import pyotp
import pytest
from fastapi.testclient import TestClient

from app.core.db import account, engine, sql, uid
from app.main import app
from app.web.routers.api import safe_cell


@pytest.fixture
def api(db, monkeypatch):
    from cryptography.fernet import Fernet

    key = Fernet.generate_key().decode()
    monkeypatch.setattr("app.auth.service.secret", lambda k: key)
    client = TestClient(app, base_url="https://localhost")
    client.headers.update(
        {
            "X-Requested-With": "desk",
            "X-Mode": "TESTNET",
            "X-Account": db["id"],
            "X-Generation": "1",
            "Idempotency-Key": uid(),
        }
    )
    challenge = client.post("/api/v1/auth/factor", json={"name": "Owner"}).json()
    data = dict(
        name="Owner",
        password=secrets.token_hex(16),
        otp=pyotp.TOTP(challenge["key"]).now(),
        challenge=challenge["challenge"],
    )
    res = client.post("/api/v1/auth/setup", json=data)
    assert res.status_code == 200
    client.headers["X-CSRF"] = res.json()["csrf"]
    client.recovery = res.json()["recovery"]
    client.password = data["password"]
    client.seed = challenge["key"]
    return client


def test_at19(api):
    for role, path in [("reader", "safety/pause"), ("operator", "policy")]:
        with engine().begin() as c:
            sql(c, "update users set role=:r", r=role)
        r = api.post("/api/v1/" + path, json={"cap": 10000, "version": 1})
        assert r.status_code == 403
    with engine().begin() as c:
        assert sql(c, "select count(*) from events where kind='command.denied'").scalar() == 2
        a = account(c)
        assert a["state"] == "READY" and a["policy"]["cap"] == "8000"


def test_api_contract(api):
    path = "/api/v1/bots"
    data = dict(name="Bot1", strategy="trend", group="safe", symbol="BTCUSDT", budget=100, stop=".05")
    assert api.post(path, json=data, headers={"X-CSRF": "bad"}).status_code == 403
    assert api.post(path, json=data, headers={"X-Generation": "0"}).status_code == 409
    r = api.post(path, json=data)
    assert r.status_code == 200 and api.post(path, json=data).json() == r.json()
    assert api.post(path, json=dict(data, budget=999)).status_code == 409
    item = path + "/" + r.json()["id"]
    assert api.patch(item, json=dict(version=1, budget=50)).status_code == 200
    api.headers["Idempotency-Key"] = uid()
    assert api.patch(item, json=dict(version=1, budget=1)).status_code == 409
    assert api.get(item).json()["body"]["budget"] == "50"
    assert api.post("/api/v1/orders", json={"side": "BUY"}).status_code in (404, 405)
    assert api.post(path, json=dict(data, symbol="X")).status_code == 422
    assert api.post("/api/v1/auth/logout", json={}).status_code == 200
    assert api.get(path).status_code == 401


def test_model_activation_by_profile(api, monkeypatch):
    import json

    import httpx

    from app.modules.research.research import TASKS
    from app.workers.tasks import work

    def answer(self, url, **kwargs):
        payload = kwargs["json"]
        sources = payload["text"]["format"]["schema"]["properties"]["sources"]
        assert sources["items"]["enum"] == ["synthetic"]
        raw = dict(summary="Test", direction="UNKNOWN", confidence=0, sources=sources["items"]["enum"])
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json=dict(
                status="completed",
                output=[dict(content=[dict(type="output_text", text=json.dumps(raw))])],
                usage={"total_tokens": 10},
            ),
        )

    monkeypatch.setattr("app.workers.tasks.read_connection", lambda _: {"token": "dummy"})
    for task in TASKS:
        api.headers["Idempotency-Key"] = uid()
        profile = dict(
            name=task,
            task=task,
            provider="OpenAI",
            model="test",
            cloud=True,
            price="0.000001",
            daily=10,
            monthly=50,
        )
        path = "/api/v1/models/" + api.post("/api/v1/models", json=profile).json()["id"]
        assert api.post(path + "/test", json={}).status_code == 202
        with engine().connect() as c, monkeypatch.context() as patch:
            patch.setattr(httpx.Client, "post", answer)
            assert work(c, "gateway")
        assert api.patch(path, json=dict(version=1, state="ACTIVE")).status_code == 200
    page = api.get("/settings?tab=models").text
    assert page.count("Test erfolgreich") == len(TASKS)
    assert page.count('user-state">ACTIVE') == len(TASKS)
    assert "Kontext / Ausgabe" in page and "4096 / 512" in page
    assert "Letzter Test" in page and 'class="tag good">Test erfolgreich' in page
    assert 'class="tag info">OpenAI' in page
    api.headers["Idempotency-Key"] = uid()
    assert api.patch(path, json=dict(version=2, prompt="Geändert")).status_code == 409


def test_model_failure_visible_in_list(api):
    from app.core.db import enc, job, put

    with engine().begin() as c:
        a = account(c)
        put(c, a, "models", "p", dict(name="Profil"), "DRAFT")
        put(c, a, "model-health", "p", dict(reason="Unbekannter Beleg"), "OPEN")
        key = job(c, a, "model", dict(id="p", test=True))
        sql(
            c,
            "update jobs set status='FAILED',result=:r where id=:i",
            r=enc("Modell vorübergehend gesperrt"),
            i=key,
        )
    page = api.get("/settings?tab=models", headers={"X-List-Only": "1"}).text
    assert "Test fehlgeschlagen" in page and "Quellen-ID stimmt nicht überein" in page


def test_dashboard_bot_activity(api, db):
    from conftest import intent

    from app.core.db import event
    from app.modules.trading.book import prepare, reserve, update_order

    with engine().begin() as c:
        event(c, db, "signal.created", dict(bot="b", reason="BUY", origin="cycle"))
        assert not reserve(c, intent(db, "cycleBUY", "0.01"))
        assert not reserve(c, intent(db, "differentBUY", "0.02"))
    page = api.get("/dashboard").text.split('class="bot-activity"')[1].split("</table>")[0]
    assert "Abgelehnt" in page and "0.10 von 1 USDT" in page
    with engine().begin() as c:
        order = reserve(c, intent(db))
        prepare(c, order["id"], 0)
        update_order(c, order["id"], "FILLED", [dict(id=1, qty=10, price=10, asset="USDT", fee=0)], 10)
        event(c, db, "signal.created", dict(bot="b", reason="HOLD"))
    page = api.get("/dashboard").text.split('class="bot-activity"')[1].split("</table>")[0]
    assert "HOLD" in page and "Abgelehnt" not in page and "Kein Handel vorgesehen" in page
    assert "Einstiege gesperrt" in page and "Schutzauftrag wird bestätigt" in page
    assert f"/orders/{order['id']}" in page and "BUY" in page


def test_reconciliation_discrepancies(api, db):
    from app.core.db import event

    with engine().begin() as c:
        cash = dict(asset="USDT", expected="12.3", actual="12.31", tolerance="0.001")
        asset = dict(asset="BTC", expected="1", actual="0.99999999", tolerance=0)
        for gaps in [[cash], [asset, dict(foreign="external-123")], []]:
            event(c, db, "reconciliation.failed", dict(gaps=gaps))
    page = api.get("/reconciliation").text
    assert "1–3 von 3" in page and "Positionen mit Schutzlücke" in page
    assert "+0.01" in page and "-0.00000001" in page
    assert "external-123" in page and "Auftragsstatus unklar" in page
    assert page.count("Zahlungsstrom belegen") == 1 and page.count("data-action-menu-button") == 3
    url = "/reconciliation?status=Mehrere+Abweichungen"
    fragment = api.get(url, headers={"X-List-Only": "1"}).text
    assert "1–1 von 1" in fragment and "external-123" in fragment and "-0.00000001" in fragment
    assert "Zahlungsstrom belegen" not in fragment


def test_protection_gap_history(api, db):
    from conftest import intent

    from app.modules.trading.book import prepare, reserve, update_order
    from app.workers.tasks import work

    with engine().begin() as c:
        buy = reserve(c, intent(db))
        prepare(c, buy["id"], 0)
        trade = dict(id=1, qty="0.125", price=10, fee=0, asset="USDT")
        update_order(c, buy["id"], "PARTIALLY_FILLED", [trade], "0.125")
    page = api.get("/reconciliation").text
    assert "Test · BTCUSDT" in page and "Kein Verkaufsauftrag" in page
    assert "Prüfung ausstehend" in page and f"/orders/{buy['id']}" in page
    with engine().connect() as c:
        assert work(c, "risk")
    page = api.get("/reconciliation").text
    assert "Aktuell keine ungedeckte Menge" in page and "STOP_LOSS_LIMIT · RESERVED" in page
    assert "Die Einstiegssperre bleibt" in page
    with engine().begin() as c:
        sell = sql(c, "select id from orders where side='SELL'").scalar_one()
        update_order(c, sell, "NEW", [], 0)
    page = api.get("/reconciliation").text
    assert "Nach Kauf" in page and "Damals 0.125" in page
    assert "Schutzauftrag · OPEN" in page and f"/orders/{sell}" in page
    with engine().begin() as c:
        # Jobs created before gap quantities were recorded only identify the bot and pair.
        sql(c, "update jobs set body=jsonb_build_object('bot','b','symbol','BTCUSDT') where task='protect'")
    page = api.get("/reconciliation").text
    assert "Auftragsmenge 0.125 BTC" in page and "Damals" not in page
    with engine().begin() as c:
        update_order(c, sell, "CANCELED", [], 0)
    page = api.get("/reconciliation").text
    assert "Nach Ende eines Verkaufsauftrags" in page and "CANCELED" in page


def test_protection_rejection(api, db):
    from app.core.db import dec
    from app.modules.trading.book import book
    from app.modules.trading.protection import monitor
    from app.workers.tasks import work

    with engine().begin() as c:
        book(c, db, "dust", "BTC", dec("0.00000001"), "fill", "b")
        monitor(c, db)
    with engine().connect() as c:
        assert work(c, "risk")
    page = api.get("/reconciliation").text
    assert "Schutzauftrag abgelehnt" in page and "Mindestwert unterschritten" in page
    assert "Kein Verkaufsauftrag" in page and "Damals 0.00000001 BTC" in page


def test_repeated_job(api):
    path = "/api/v1/reconciliations"
    first = api.post(path, json={})
    second = api.post(path, json={})
    assert first.status_code == second.status_code == 202 and first.json()["id"] == second.json()["id"]
    assert api.post(path, json={"another": True}).status_code == 409
    with engine().begin() as c:
        assert sql(c, "select count(*) from jobs where id=:j", j=first.json()["id"]).scalar() == 1


def test_mfa(api):
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()-interval '301 seconds'")
        sql(c, "update accounts set hard=true,state='BLOCKED',reason='test' where current_run")
    assert api.post("/api/v1/settings/mode", json={"mode": "LIVE"}).status_code == 403
    password = secrets.token_hex(20)
    data = dict(name="Owner", password=password, recovery=api.recovery)
    assert "key" in api.post("/api/v1/auth/recover", json=data).json()
    assert api.post("/api/v1/auth/recover", json=data).status_code == 403
    assert api.get("/api/v1/dashboard").status_code == 401

    with engine().begin() as c:
        assert account(c)["hard"] and account(c)["state"] == "BLOCKED"


def test_categories(api):
    from app.core.db import put
    from app.modules.research.research import CATEGORIES

    with engine().begin() as c:
        for cat in CATEGORIES:
            put(c, account(c), "sources", cat, dict(name=cat, category=cat), "DRAFT")
    assert len(CATEGORIES) == 8
    for cat in CATEGORIES:
        items = api.get("/api/v1/sources", params={"category": cat}).json()
        assert len(items) == 1 and items[0]["id"] == cat and items[0]["state"] == "DRAFT"


def test_dataset_export(api):
    from app.core.db import now
    from app.integrations.market import candle

    with engine().begin() as c:
        t = now()
        for price in (10, 11):
            candle(c, "BTCUSDT", "15m", t, dict(close=price, closed=True), True)
    data = api.get("/api/v1/datasets").json()
    assert data["filters"] and data["timestamp"]
    assert [(r["revision"], r["body"]["close"]) for r in data["candles"]] == [(1, 10), (2, 11)]


def test_reduction(api, db):
    from decimal import Decimal

    from app.core.db import doc, one, put
    from app.modules.trading.book import book
    from app.workers.tasks import work

    with engine().begin() as c:
        bot = doc(c, db, "bots", "b")
        put(c, db, "bots", "other", dict(bot["body"], name="Other", symbol="ETHUSDT"), "PAUSED")
        for name, asset in [("b", "BTC"), ("other", "ETH")]:
            book(c, db, name, asset, Decimal(5), "fill", name)
    path = "/api/v1/safety/reduce"
    data = dict(items=[dict(bot="b", quantity="3", price="10"), dict(bot="other", quantity=1, price="10")])
    reply = api.post(path + "-preview", json=data)
    assert reply.status_code == 200, reply.text
    preview = reply.json()
    assert [r["status"] for r in preview["rows"]] == ["PRÜFBAR", "OFFEN"]
    assert Decimal(preview["rows"][0]["remaining"]) == 2 and Decimal(preview["rows"][1]["remaining"]) == 5
    data.update(preview=preview["preview"], confirm=db["id"])
    data["items"][0]["quantity"] = "1"
    assert api.post(path, json=data).status_code == 409
    data["items"][0]["quantity"] = "3"
    with engine().begin() as c:
        assert not one(c, "select * from jobs where task='risk'")
        sql(c, "update sessions set mfa_at=now()-interval '310 seconds'")
    assert api.post(path, json=data).status_code == 403
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()")
    first = api.post(path, json=data)
    assert first.status_code == 202 and first.json()["rows"][0]["job"]
    assert first.json() == api.post(path, json=data).json()
    assert api.post(path, json=data, headers={"Idempotency-Key": uid()}).status_code == 409
    with engine().connect() as c:
        assert work(c, "risk")
        orders = sql(c, "select side,symbol,qty from orders").all()
        assert orders == [("SELL", "BTCUSDT", 3)]


def test_redaction(api, db, capsys):
    import httpx

    from app.core.db import Problem
    from app.modules.research.research import Profile, article, model
    from app.workers.tasks import telegram

    marker = "private-" + secrets.token_hex(12)
    response = api.post("/api/v1/auth/login", json={"name": "Owner", "password": marker, "otp": "000000"})
    assert response.status_code == 401 and marker not in response.text
    with engine().begin() as c:
        item = article(c, db, dict(source="local", text=marker, license="META"))
        assert item["body"]["text"] is None
    captured = []

    def sink(request):
        captured.append(request.content.decode())
        return httpx.Response(200, json={"ok": True})

    with httpx.Client(transport=httpx.MockTransport(sink)) as client:
        with pytest.raises(Problem):
            model(
                Profile(name="Test", task="Bericht", provider="OpenAI", model="Test"),
                dict(id="t", text=marker, license="META"),
                client,
                marker,
            )
        assert not captured
        telegram(client, marker, "synthetic", "TESTNET", "CRITICAL")
    for path in ("news", "audit", "export", "ledger", "model-runs", "alerts"):
        result = api.get("/api/v1/" + path)
        assert result.status_code == 200 and all(
            private not in result.text for private in (marker, api.recovery, *api.cookies.values())
        )
    assert len(captured) == 1 and marker not in captured[0]
    stdout, stderr = capsys.readouterr()
    assert marker not in stdout + stderr


def test_csv(api):
    assert safe_cell(" =1") == "' =1" and safe_cell(-35) == -35
    assert "10000" in api.get("/api/v1/export").text


def test_roles(db):
    from sqlalchemy.exc import ProgrammingError

    for role, query in (
        ("web", "delete from ledger"),
        ("research", "update orders set qty=1"),
        ("risk", "update accounts set policy='{}'"),
        ("execution", "delete from events"),
        ("gateway", "update docs set state='RUNNING' where kind='bots'"),
    ):
        with pytest.raises(ProgrammingError), engine().begin() as c:
            sql(c, "set local role " + role)
            sql(c, query)


def test_initial_setup(db, monkeypatch):
    from cryptography.fernet import Fernet

    from app.auth.service import crypt

    key = Fernet.generate_key().decode()
    monkeypatch.setattr("app.auth.service.secret", lambda k: key)
    client = TestClient(app, base_url="http://127.0.0.1:8000", headers={"X-Requested-With": "desk"})
    factor_url = "/api/v1/auth/factor"
    setup_url = "/api/v1/auth/setup"
    name = {"name": "Test"}
    assert client.post(factor_url, json=name, headers={"Origin": "https://example.org"}).status_code == 403
    assert client.post(factor_url, json=name, headers={"X-Forwarded-For": "127.0.0.1"}).status_code == 403
    assert client.post(factor_url, json=name, headers={"Host": "desk.example.org"}).status_code == 403
    with monkeypatch.context() as m:
        m.setenv("APP_HOST", "0.0.0.0")
        assert client.post(factor_url, json=name).status_code == 403
    challenge = client.post(factor_url, json=name).json()
    assert challenge["qr"].startswith("data:image/png;base64,")
    assert challenge["key"] != client.post(factor_url, json=name).json()["key"]
    code = pyotp.TOTP(challenge["key"]).now()
    data = dict(**name, password=secrets.token_hex(20), otp=code, challenge=challenge["challenge"])
    expired = crypt().encrypt_at_time(crypt().decrypt(data["challenge"].encode()), current_time=1).decode()
    for change in [{"name": "Other"}, {"challenge": "invalid"}, {"challenge": expired}, {"otp": "invalid"}]:
        assert client.post(setup_url, json={**data, **change}).status_code == 403
    response = client.post(setup_url, json=data, headers={"Origin": "http://127.0.0.1:8000"})
    assert response.status_code == 200 and "HttpOnly" in response.headers["set-cookie"]
    assert "Secure" not in response.headers["set-cookie"]
    assert client.post(setup_url, json=data).status_code == 403
    assert client.post(factor_url, json=name).status_code == 403
    assert "QR-Code anzeigen" not in client.get("/login").text


def test_proxy_login(api, monkeypatch):
    monkeypatch.setattr("app.main.PUBLIC_ORIGIN", "https://desk.example.org")
    password = secrets.token_hex(20)
    key = api.post(
        "/api/v1/auth/recover", json=dict(name="Owner", password=password, recovery=api.recovery)
    ).json()["key"]
    response = api.post(
        "http://desk.example.org/api/v1/auth/login",
        headers={"Origin": "https://desk.example.org"},
        json=dict(name="Owner", password=password, otp=pyotp.TOTP(key).now()),
    )
    assert response.status_code == 200
    assert "Secure" in response.headers["set-cookie"] and "HttpOnly" in response.headers["set-cookie"]


def test_invite_factor(api):
    name = {"name": "Second"}
    factor = api.post("/api/v1/auth/user-factor", json=name).json()
    data = dict(
        **name,
        password=secrets.token_hex(20),
        otp=pyotp.TOTP(factor["key"]).now(),
        challenge=factor["challenge"],
        role="reader",
    )
    assert api.post("/api/v1/auth/add-user", json=data).status_code == 200
    assert api.post("/api/v1/auth/user-factor", json=name).status_code == 409


def test_connection_settings(api, monkeypatch):
    from cryptography.fernet import Fernet

    from app.integrations import connections

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(connections, "secret", lambda k: key)
    url = "/api/v1/settings/connections"
    token = secrets.token_hex(24)
    data = dict(provider="openai", token=token, version=0)

    def send(body):
        return api.post(url, json=body, headers={"Idempotency-Key": uid()})

    assert send(data).status_code == 200
    assert send(data).status_code == 409
    assert connections.read_connection("openai") == {"token": token}
    for path in ("/settings?tab=connections", "/settings?tab=models", "/api/v1/audit", "/api/v1/settings"):
        res = api.get(path)
        assert res.status_code == 200 and token not in res.text
    with engine().begin() as c:
        assert token not in sql(c, "select payload from connection_settings").scalar()
        sql(c, "set local role news")
        assert sql(c, "select count(*) from connection_settings").scalar() == 0
        sql(c, "reset role")
        sql(c, "set local role gateway")
        assert sql(c, "select count(*) from connection_settings").scalar() == 1
    assert send(dict(provider="openai", version=1, remove=True)).status_code == 200
    with pytest.raises(FileNotFoundError):
        connections.read_connection("openai")
    assert send(dict(provider="ollama", version=0, host="invalid.test")).status_code == 422
    assert (
        send(dict(provider="feed", version=0, alias="wire", host="example.org", token=token)).status_code
        == 200
    )
    assert connections.read_connection("feed-wire")["host"] == "example.org"
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()-interval '6 minutes'")
    assert send(dict(data, version=2)).status_code == 403
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()")
        sql(c, "update users set role='operator'")
    assert send(dict(data, version=2)).status_code == 403
    assert "connect-live" not in api.get("/settings?tab=connections").text
    assert api.get("/settings?tab=models").url.path == "/settings"
    assert "Modellprofile" not in api.get("/models").text


def test_exchange_keys(api, monkeypatch):
    from cryptography.fernet import Fernet

    from app.integrations import connections

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(connections, "secret", lambda k: key)
    url = "/api/v1/settings/connections"
    data = dict(provider="testnet", version=0, api=secrets.token_hex(24), private=secrets.token_hex(24))
    with engine("TESTNET").begin() as c:
        sql(c, "update accounts set enabled=true")
    assert api.post(url, json=data).status_code == 409
    with engine("TESTNET").begin() as c:
        sql(c, "update accounts set enabled=false")
    assert api.post(url, json=data).status_code == 200
    assert connections.read_connection("testnet")["private"] == data["private"]
    assert connections.read_connection("live") is None
    for response in (api.get("/settings"), api.get("/api/v1/audit")):
        assert data["api"] not in response.text and data["private"] not in response.text


def test_live_list(api):
    from app.core.db import put

    with engine().begin() as c:
        a = account(c)
        for i in range(27):
            put(c, a, "models", str(i), dict(name="Modell " + str(i)), "ACTIVE" if i < 23 else "PAUSED")
    response = api.get(
        "/settings?tab=models&size=10&page=3&status=ACTIVE&q=Modell", headers={"X-List-Only": "1"}
    )
    assert response.status_code == 200
    assert "21–23 von 23" in response.text and "Modell 0" in response.text
    assert "<aside" not in response.text and 'name="json"' not in response.text
    assert len(api.get("/api/v1/models?status=PAUSED").json()) == 4
    assert "0–0 von 0" in api.get("/models?q=missing").text


def test_connection_check(api, monkeypatch):
    from cryptography.fernet import Fernet

    from app.workers.tasks import work

    key = Fernet.generate_key().decode()
    monkeypatch.setattr("app.integrations.connections.secret", lambda k: key)
    monkeypatch.setenv("ISOLATED", "1")
    path = "/api/v1/settings/connections"
    token = secrets.token_hex(24)
    assert api.post(path, json=dict(provider="openai", token=token, version=0)).status_code == 200

    def check(version=1):
        return api.post(
            path + "/test", json=dict(name="openai", version=version), headers={"Idempotency-Key": uid()}
        )

    assert check(0).status_code == 409
    res = check()
    assert res.status_code == 202, res.text
    assert check().status_code == 429
    with engine().connect() as c:
        assert not work(c, "execution", checks_only=True)
        assert work(c, "gateway", checks_only=True)
    status = api.get("/api/v1/jobs/" + res.json()["id"])
    assert token not in status.text
    assert status.json()["result"]["ok"] is False
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()-interval '301 seconds'")
    assert check().status_code == 403
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()")
        sql(c, "update users set role='operator'")
    assert check().status_code == 403


def test_model_settings_redirect(api):
    res = api.get("/models?q=one%20two&page=2", follow_redirects=False)
    assert res.status_code == 308 and res.headers["location"].startswith("/settings?tab=models")
    assert "page=2" in res.headers["location"]
    assert 'href="/models"' not in api.get("/settings").text


def test_stream_ends_after_logout(api, monkeypatch):
    from types import SimpleNamespace

    from app.web.routers import api as routes

    def expire(_):
        with engine().begin() as c:
            sql(c, "delete from sessions")

    monkeypatch.setattr(routes, "time", SimpleNamespace(sleep=expire))
    response = api.get("/api/v1/stream")
    assert response.status_code == 200 and response.text.startswith("data: ")
    assert response.text.endswith("event: session-ended\ndata: {}\n\n")
    assert api.get("/api/v1/stream").status_code == 401


def test_step_up(api):
    with engine().begin() as c:
        sql(c, "update users set last_step=0")
        expires = sql(c, "update sessions set mfa_at=now()-interval '10 minutes' returning expires").scalar()
    assert api.post("/api/v1/auth/user-factor", json={"name": "New"}).json()["code"] == "MFA_REQUIRED"
    assert api.post("/api/v1/models", json={}).status_code == 422
    assert api.post("/api/v1/auth/reauth", json=dict(otp="bad")).status_code == 401
    original = api.cookies["session"]
    code = pyotp.TOTP(api.seed).now()
    res = api.post("/api/v1/auth/reauth", json=dict(otp=code))
    assert res.status_code == 200 and api.cookies["session"] != original
    api.headers["X-CSRF"] = res.json()["csrf"]
    assert api.post("/api/v1/auth/user-factor", json={"name": "New"}).status_code == 200
    assert api.post("/api/v1/auth/reauth", json=dict(otp=code)).status_code == 401
    with engine().begin() as c:
        assert sql(c, "select expires from sessions").scalar_one() == expires
        sql(c, "update users set role='reader'")
        sql(c, "update sessions set mfa_at=now()-interval '6 minutes'")
    assert api.post("/api/v1/auth/user-factor", json={"name": "New"}).json()["code"] == "DESK_403"


def test_change_authenticator(api):
    from app.auth.service import crypt
    from app.core.db import digest

    with engine().begin() as c:
        sql(c, "update users set last_step=0")
        sql(c, "insert into sessions(token,name,csrf) values('other','Owner','other')")
    start = "/api/v1/auth/device-factor"
    finish = "/api/v1/auth/change-device"
    proof = dict(password=api.password, otp=pyotp.TOTP(api.seed).now(), name="Other")
    assert api.post(start, json=dict(proof, password="invalid")).status_code == 401
    assert api.post(start, json=dict(proof, otp="invalid")).status_code == 401
    challenge = api.post(start, json=proof).json()
    assert challenge["qr"].startswith("data:image/png")
    payload = dict(challenge=challenge["challenge"], otp=pyotp.TOTP(challenge["key"]).now())
    assert api.post(finish, json=dict(payload, otp="invalid")).status_code == 403
    with engine().begin() as c:
        assert crypt().decrypt(sql(c, "select mfa from users").scalar().encode()).decode() == api.seed
    result = api.post(finish, json=payload).json()
    api.headers["X-CSRF"] = result["csrf"]
    assert api.post(finish, json=payload).status_code == 403
    with engine().begin() as c:
        assert sql(c, "select count(*) from sessions").scalar() == 1
        assert crypt().decrypt(sql(c, "select mfa from users").scalar().encode()).decode() == challenge["key"]
        assert (
            sql(c, "select recovery from users").scalar()
            == digest(result["recovery"])
            != digest(api.recovery)
        )
        assert sql(c, "select count(*) from events where kind='user.mfa_changed'").scalar() == 1
    audit = api.get("/api/v1/audit").text
    assert result["recovery"] not in audit and challenge["key"] not in audit


def test_security_own_row(api):
    with engine().begin() as c:
        sql(
            c,
            "insert into users(name,role,password,mfa,recovery) select 'Hidden','owner',password,mfa,recovery from users",
        )
        sql(c, "update users set role='reader' where name='Owner'")
    page = api.get("/settings?tab=security")
    assert "Hidden" not in page.text and 'data-open="device"' in page.text
    assert 'data-open="reauth"' not in page.text and 'data-open="account"' not in page.text
    assert api.get("/api/v1/users").status_code == 403


def test_ollama_connection_settings(api, monkeypatch):
    from cryptography.fernet import Fernet

    from app.integrations import connections

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(connections, "secret", lambda k: key)
    path = "/api/v1/settings/connections"
    token = secrets.token_urlsafe(20)

    def save(version, **opts):
        return api.post(
            path, json=dict(provider="ollama", version=version, **opts), headers={"Idempotency-Key": uid()}
        )

    assert save(0, host="ollama").status_code == 200
    assert connections.read_connection("ollama") == dict(
        host="ollama", port=11434, scheme="http", api_path="/api"
    )
    values = dict(host="models.lan", scheme="https", port=8443, api_path="/local/api")
    assert save(1, **values, token=token).status_code == 200
    page = api.get("/settings?tab=connections")
    assert page.status_code == 200 and 'value="models.lan"' in page.text and 'value="8443"' in page.text
    assert token not in page.text and token not in api.get("/api/v1/audit").text
    assert save(2, **values, token="").status_code == 200
    assert connections.read_connection("ollama") == dict(values, token=token)
    assert save(3, **dict(values, host="other.lan")).status_code == 422
    assert save(3, **dict(values, scheme="http"), token=token).status_code == 422
    assert save(3, **values, clear_token="on").status_code == 200
    assert connections.read_connection("ollama") == values
    assert save(4, remove=True).status_code == 200
    assert api.get("/settings?tab=connections").status_code == 200
