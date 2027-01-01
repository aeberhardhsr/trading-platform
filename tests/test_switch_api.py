from test_api import api as api

from app.core.db import engine, sql, uid


def test_ui_switch(api, db):
    path = "/api/v1/settings/mode"
    for _ in range(2):
        reply = api.post(path, json={"mode": "LIVE"})
        assert reply.status_code == 200 and reply.json()["generation"] == 2
    assert "live-01" in api.get("/settings").text
    assert api.post("/api/v1/safety/pause", json={}).status_code == 409
    api.headers.update(
        {"X-Mode": "LIVE", "X-Account": "live-01", "X-Generation": "2", "Idempotency-Key": uid()}
    )
    assert not api.get("/api/v1/settings").json()["account"]["enabled"]
    assert api.post(path, json={"mode": "TESTNET"}).json()["generation"] == 3
    assert api.get("/api/v1/dashboard").json()["snapshot"]["equity"] == "10000"
    with engine().begin() as c:
        sql(c, "update sessions set mfa_at=now()-interval '6 minutes'")
    api.headers.update(
        {"X-Mode": "TESTNET", "X-Account": db["id"], "X-Generation": "3", "Idempotency-Key": uid()}
    )
    assert api.post(path, json={"mode": "LIVE"}).status_code == 403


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
    from app.core.db import account, dec
    from app.modules.trading.book import book

    with engine().begin() as c:
        for _ in range(4):
            book(c, account(c), uid(), "USDT", dec(50), "flow", other="external")
    rows = api.get("/api/v1/ledger?size=2&page=3&sort=asc").json()
    assert len(rows) == 1 and rows[0]["amount"] == "50"
    assert api.get("/api/v1/ledger?q=Nonexistent").json() == []
    assert api.get("/api/v1/metrics").json()[0]["service"] == "market"
    assert api.post("/api/v1/reconciliations", json={}).status_code == 202
