import httpx
import pytest

from app.integrations import probes


@pytest.mark.parametrize(
    "provider,values,path,payload",
    [
        ("testnet", dict(api="test", private="secret"), "/api/v3/account", dict(uid=1, accountType="SPOT")),
        ("live", dict(api="test", private="secret"), "/api/v3/account", dict(uid=2, accountType="SPOT")),
        ("openai", dict(token="secret"), "/v1/models", dict(data=[])),
        ("ollama", dict(host="ollama"), "/api/tags", dict(models=[])),
        (
            "telegram",
            dict(token="secret", channel="1"),
            "/botsecret/getChat",
            dict(ok=True, result=dict(id=1)),
        ),
        ("hosts", dict(hosts="news.example.org"), "/", {}),
        ("feed", dict(host="news.example.org", token="secret"), "/rss", {}),
    ],
)
def test_read_only(monkeypatch, provider, values, path, payload):
    monkeypatch.setattr(probes, "safe_url", lambda url, hosts: ("news.example.org", "93.184.216.34"))

    def respond(req):
        assert req.method == ("HEAD" if provider == "hosts" else "GET")
        assert req.url.path == path
        if provider in ("openai", "feed"):
            assert req.headers["Authorization"] == "Bearer secret"
        if provider in ("hosts", "feed"):
            assert req.url.host == "93.184.216.34"
            assert req.headers["host"] == req.extensions["sni_hostname"] == "news.example.org"
        if provider in ("live", "testnet"):
            assert "signature" in req.url.params
            assert ("testnet" in req.url.host) == (provider == "testnet")
        return httpx.Response(200, json=payload)

    with httpx.Client(transport=httpx.MockTransport(respond)) as client:
        result = probes.check_endpoint(
            client, provider, values, hosts=["news.example.org"], urls=["https://news.example.org/rss"]
        )
    assert result and "secret" not in result


def test_restrict_destinations():
    with httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("unexpected request"))) as client:
        assert not probes.check_endpoint(client, "ollama", {"host": "localhost"})
        with pytest.raises(ValueError):
            probes.check_endpoint(
                client,
                "feed",
                {"host": "news.example.org", "token": "secret"},
                hosts=["news.example.org"],
                urls=["https://other.example.org/"],
            )


def test_redacted_check(monkeypatch):
    monkeypatch.setenv("ISOLATED", "0")
    monkeypatch.setenv("DB_ROLE", "gateway")
    monkeypatch.setattr(probes, "read_connection", lambda name, version: dict(token="secret"))

    def denied(self, *args, **kwargs):
        return httpx.Response(401, request=httpx.Request("GET", "https://example.org/secret"), text="secret")

    monkeypatch.setattr(httpx.Client, "get", denied)
    j = dict(created=probes.now(), attempts=1, body=dict(name="openai", version=1))
    result = probes.run_check(None, None, j)
    assert not result["ok"] and "401" in result["message"] and "secret" not in str(result)


@pytest.mark.parametrize("role", ["execution", "news", "gateway", "watchdog"])
def test_probe_queue_roles(db, role):
    from sqlalchemy.exc import DBAPIError

    from app.core.db import claim, engine, finish, job, sql

    task = "check-" + role
    with engine().begin() as c:
        sql(c, "set local role web")
        key = job(c, db, task, dict(name="example", version=1))
    with pytest.raises(DBAPIError, match="queue access denied"):
        with engine().begin() as c:
            sql(c, "set local role risk")
            claim(c, [task])
    with engine().begin() as c:
        sql(c, "set local role " + role)
        item = claim(c, [task])
        assert item["id"] == key
        finish(c, item, dict(ok=True))


def test_saved_feed_check(db, monkeypatch):
    from cryptography.fernet import Fernet

    from app.core.db import engine, put
    from app.integrations import connections

    key = Fernet.generate_key().decode()
    monkeypatch.setattr(connections, "secret", lambda k: key)
    user = dict(role="owner", mfa_at=probes.now())
    source = dict(auth="wire", url="https://news.example.org/rss", cost=0)
    feed = dict(provider="feed", alias="wire", host="news.example.org", token="secret", version=0)
    with engine().begin() as c:
        connections.save_connection(c, user, dict(provider="hosts", hosts="news.example.org", version=0))
        connections.save_connection(c, user, feed)
        put(c, db, "sources", "free", source, "ACTIVE")
        put(c, db, "sources", "paid", dict(source, cost=1), "ACTIVE")
        put(c, db, "sources", "old", source, "ARCHIVED")
    # The worker reads committed credentials on a separate connection.
    with engine().begin() as c:
        job = dict(created=probes.now(), attempts=1, body=dict(name="feed-wire", version=1))
        monkeypatch.setenv("ISOLATED", "0")
        monkeypatch.setenv("DB_ROLE", "news")
        sent = []
        monkeypatch.setattr(
            probes, "public_request", lambda client, url, hosts, token: sent.append((url, hosts, token))
        )
        result = probes.run_check(c, db, job)
        assert result["ok"], result
        assert sent == [(source["url"], ["news.example.org"], "secret")]
        connections.save_connection(c, user, dict(feed, token="changed", version=1))
    with engine().begin() as c:
        assert not probes.run_check(c, db, job)["ok"]
        assert len(sent) == 1


@pytest.mark.parametrize("failure", [TimeoutError, httpx.ConnectError, ValueError, RuntimeError])
def test_probe_failure(monkeypatch, failure):
    def fail(*args, **kwargs):
        raise failure("private")

    monkeypatch.setenv("ISOLATED", "0")
    monkeypatch.setenv("DB_ROLE", "gateway")
    monkeypatch.setattr(probes, "read_connection", lambda name, version: dict(token="private"))
    monkeypatch.setattr(probes, "check_endpoint", fail)
    job = dict(created=probes.now(), attempts=1, body=dict(name="openai", version=1))
    result = probes.run_check(None, None, job)
    assert not result["ok"] and "private" not in str(result)
    assert "abgelaufen" in probes.run_check(None, None, dict(job, attempts=2))["message"]
    monkeypatch.setenv("DB_ROLE", "execution")
    assert "Unzuständiger" in probes.run_check(None, None, job)["message"]
