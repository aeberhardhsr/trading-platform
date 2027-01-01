import json

from test_api import api as api
from test_modes import profile

from app.core.db import account, enc, engine, sql, uid


def test_ui_switch(api, db):
    path = "/api/v1/settings/"
    data = json.loads(enc(profile(db)))
    preview = api.post(path + "pilot-preview", json=data)
    assert preview.status_code == 200
    approval = api.post(path + "pilot-approve", json=preview.json())
    assert approval.status_code == 200
    with engine("LIVE").begin() as c:
        sql(c, "update accounts set sync=now()")
    token = uid()
    h = {"Idempotency-Key": token}
    for _ in range(2):
        reply = api.post(path + "mode", json={"mode": "LIVE"}, headers=h)
        assert reply.status_code == 200 and reply.json()["generation"] == 2
    assert "live-01" in api.get("/settings").text
    assert api.post("/api/v1/deposit", json=dict(reference="oops", amount=50)).status_code == 409
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()-interval '6 minutes'")
    api.headers.update(
        {"X-Mode": "LIVE", "X-Generation": "2", "X-Account": "live-01", "Idempotency-Key": uid()}
    )
    assert api.post(path + "mode", json={"mode": "PAPER"}).json()["mode"] == "PAPER"
    assert api.get("/api/v1/dashboard").json()["snapshot"]["equity"] == "10000"
    with engine("LIVE").begin() as c:
        assert not account(c)["enabled"]
        live_version = account(c)["version"]
    api.headers.update(
        {"X-Mode": "PAPER", "X-Generation": "3", "X-Account": db["id"], "Idempotency-Key": uid()}
    )
    assert api.post(path + "mode", json={"mode": "LIVE"}).status_code == 403
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()")
    assert api.post("/api/v1/deposit", json={"reference": "paper-only", "amount": 100}).status_code == 200
    assert api.get("/api/v1/dashboard").json()["snapshot"]["equity"] == "10100"
    api.headers["Idempotency-Key"] = uid()
    assert api.post(path + "mode", json={"mode": "LIVE"}).json()["generation"] == 4
    with engine("LIVE").begin() as c:
        current = account(c)
        assert current["enabled"] and current["state"] == "READY" and current["version"] == live_version
        assert not sql(c, "select 1 from ledger where ref='paper-only'").scalar()
        assert not sql(c, "select 1 from orders").scalar()
    api.headers.update(
        {"X-Mode": "LIVE", "X-Generation": "4", "X-Account": "live-01", "Idempotency-Key": uid()}
    )
    assert api.post(path + "mode", json={"mode": "PAPER"}).json()["generation"] == 5
    assert api.get("/api/v1/dashboard").json()["snapshot"]["equity"] == "10100"


def test_api_failures(api):
    assert api.post("/api/v1/safety/pause", json={}).status_code == 200
    r = api.get("/api/v1/health/ready")
    assert r.status_code == 503 and r.json()["retry"]
    for i in range(13):
        r = api.post("/api/v1/auth/login", json={"name": "absent", "password": "hidden"})
        assert r.status_code == (429 if i == 12 else 401)
        assert "hidden" not in r.text and r.json()["correlation"]


def test_pages(api):
    assert api.get("/dashboard").headers["Content-Security-Policy"].startswith("default-src 'self'")
    for _ in range(4):
        api.headers["Idempotency-Key"] = uid()
        api.post("/api/v1/deposit", json=dict(amount=50, reference=uid()))
    rows = api.get("/api/v1/ledger?size=2&page=3&sort=asc").json()
    assert len(rows) == 1 and rows[0]["amount"] == "50"
    assert api.get("/api/v1/ledger?q=Nonexistent").json() == []
    assert api.get("/api/v1/metrics").json()[0]["service"] == "market"
    assert api.post("/api/v1/reconciliations", json={}).status_code == 202
