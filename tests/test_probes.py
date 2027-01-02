import json

import httpx
import pytest

from app.core.db import Problem
from app.integrations import probes


@pytest.mark.parametrize(
    "provider,values,path,payload",
    [
        ("testnet", dict(api="test", private="secret"), "/api/v3/account", dict(uid=1, accountType="SPOT")),
        ("live", dict(api="test", private="secret"), "/api/v3/account", dict(uid=2, accountType="SPOT")),
        ("openai", dict(token="secret"), "/v1/models", dict(data=[])),
        ("ollama", dict(host="ollama"), "/api/tags", dict(models=[])),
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


@pytest.mark.parametrize("status,accepted", [(200, True), (200, False), (403, False)])
def test_telegram_check_sends_once(monkeypatch, status, accepted):
    monkeypatch.setenv("ISOLATED", "0")
    monkeypatch.setenv("DB_ROLE", "watchdog")
    monkeypatch.setattr(
        probes, "read_connection", lambda name, version: dict(token="123:secret", channel="-42")
    )
    sent = []

    def respond(self, request):
        sent.append(request)
        return httpx.Response(
            status, json=dict(ok=accepted, description="private", result=dict(message_id=1))
        )

    monkeypatch.setattr(httpx.HTTPTransport, "handle_request", respond)
    job = dict(created=probes.now(), attempts=1, body=dict(name="telegram", version=1))
    result = probes.run_check(None, None, job)
    assert result["ok"] is accepted
    assert "secret" not in str(result) and "private" not in str(result) and "-42" not in str(result)
    if accepted:
        assert "Testnachricht" in result["message"]
    if status == 403:
        assert "Senderechte" in result["message"]
    assert not probes.run_check(None, None, dict(job, attempts=2))["ok"]
    assert len(sent) == 1
    assert (
        sent[0].method == "POST" and str(sent[0].url) == "https://api.telegram.org/bot123:secret/sendMessage"
    )
    assert json.loads(sent[0].content) == dict(
        chat_id="-42", text="Alpina · Testnachricht\nDie Telegram-Verbindung funktioniert."
    )


def test_restrict_destinations():
    with httpx.Client(transport=httpx.MockTransport(lambda r: pytest.fail("unexpected request"))) as client:
        with pytest.raises(Problem):
            probes.check_endpoint(client, "ollama", {"host": "localhost"})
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


@pytest.mark.parametrize(
    "values",
    [
        dict(host="127.0.0.1"),
        dict(host="::1"),
        dict(host="169.254.169.254"),
        dict(host="8.8.8.8"),
        dict(host="http://host.lan"),
        dict(host="name@server"),
        dict(host="host:123"),
        dict(host="db"),
        dict(scheme="file"),
        dict(port="0"),
        dict(port=65536),
        dict(port=1.1),
        dict(api_path="/prefix/../api"),
        dict(api_path="/api?secret"),
        dict(api_path="/%2e/api"),
    ],
)
def test_invalid_ollama_settings(values):
    from app.integrations.ollama import settings

    with pytest.raises(Problem):
        settings({"host": "ollama", **values})


def test_custom_ollama_probe_and_chat(monkeypatch):
    import json

    from app.integrations import ollama
    from app.modules.research.research import Profile, model

    monkeypatch.setattr(
        ollama.socket, "getaddrinfo", lambda *a, **kw: [(0, 0, 0, "", ("192.168.10.5", 8443))]
    )
    values = dict(
        host="models.lan", scheme="https", port="8443", api_path="/ollama/api/", token="proxy-secret"
    )
    calls = []

    def respond(request):
        calls.append((request.method, request.url.path))
        assert (
            request.url.host == "192.168.10.5" and request.url.port == 8443 and request.url.scheme == "https"
        )
        assert (
            request.extensions["sni_hostname"] == "models.lan"
            and request.headers["host"] == "models.lan:8443"
        )
        assert request.headers["authorization"] == "Bearer proxy-secret"
        if request.method == "GET":
            return httpx.Response(200, json={"models": [{"name": "local"}]})
        result = json.dumps(dict(summary="Test", direction="UNKNOWN", confidence=0.2, sources=["ref"]))
        return httpx.Response(200, json={"message": {"content": result}, "eval_count": 5})

    with httpx.Client(transport=httpx.MockTransport(respond)) as c:
        assert "1 lokale" in probes.check_endpoint(c, "ollama", values)
        p = Profile(name="Test", task="Bericht", provider="Ollama", model="local")
        assert model(p, dict(id="ref", license="LOCAL", text="Test"), c, ollama=values)[1] == 5
    assert calls == [("GET", "/ollama/api/tags"), ("POST", "/ollama/api/chat")]


def test_ollama_redirect_and_dns(monkeypatch):
    from app.integrations import ollama

    assert (
        ollama.endpoint(dict(host="host.docker.internal"), "chat")[0]
        == "http://host.docker.internal:11434/api/chat"
    )
    assert ollama.endpoint(dict(host="fd00::1", port=8888), "tags")[0] == "http://[fd00::1]:8888/api/tags"
    monkeypatch.setattr(
        ollama.socket,
        "getaddrinfo",
        lambda *a, **kw: [(0, 0, 0, "", (ip, 11434)) for ip in ("10.0.1.1", "8.8.8.8")],
    )
    with pytest.raises(Problem):
        ollama.endpoint(dict(host="models.lan"), "tags")

    def redirect(req):
        assert req.url.host == "10.0.1.1" and "authorization" not in req.headers
        return httpx.Response(302, headers={"Location": "https://example.org/"})

    with (
        httpx.Client(transport=httpx.MockTransport(redirect), follow_redirects=True) as c,
        pytest.raises(httpx.HTTPStatusError),
    ):
        probes.check_endpoint(c, "ollama", dict(host="10.0.1.1"))
