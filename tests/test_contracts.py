import json
import threading
from decimal import Decimal as D
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from conftest import intent
from websockets.sync.server import serve

from app.core.db import Problem, engine, sql
from app.integrations.broker import Binance, stream_event
from app.modules.research.research import Profile, Source, article, fetch, model, parse_feed, quality
from app.modules.trading.book import prepare, reserve, snapshot, update_order


@pytest.fixture
def server():
    requests = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            path = urlsplit(self.path)
            payload = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
            requests.append((self.command, path.path, payload))
            result = dict(status="NEW", orderId=33, executedQty="0")
            if path.path.endswith("account"):
                result = {"balances": [{"asset": "USDT", "free": "10000", "locked": "0"}]}
            if path.path.endswith("time"):
                result = {"serverTime": 10000}
            if path.path.endswith("openOrders"):
                result = []
            if path.path.endswith("myTrades"):
                pos = int(parse_qs(path.query)["fromId"][0])
                result = [dict(id=i) for i in range(1000)] if pos == 0 else [dict(id=1000)]
            if self.command == "DELETE":
                result = {"status": "CANCELED", "restriction": parse_qs(path.query).get("cancelRestrictions")}
            if "model" in payload:
                raw = json.dumps(dict(summary="Test", direction="UNKNOWN", confidence=0.2, sources=["ref"]))
                if "messages" in payload:
                    result = dict(message={"content": raw}, eval_count=5)
                else:
                    result = dict(
                        status="completed",
                        output=[dict(content=[dict(type="output_text", text=raw)])],
                        usage={"total_tokens": 5},
                    )
            if path.path.endswith("sendMessage"):
                result = {"ok": True}
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(result).encode())

        do_POST = do_DELETE = do_GET

    http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()

    class Local(httpx.Client):
        def send(self, r, **kw):
            r.url = r.url.copy_with(scheme="http", host="127.0.0.1", port=http.server_port)
            return super().send(r, **kw)

    with Local(trust_env=False) as client:
        yield client, requests
    http.shutdown()


@pytest.mark.parametrize("mode", ["TESTNET", "LIVE"])
def test_rest(mode, server):
    client, requests = server
    b = Binance(mode, "dummy", "synthetic", client)
    order = dict(
        id="test",
        aid=mode.lower() + "-01",
        symbol="BTCUSDT",
        side="BUY",
        qty=D(1),
        price=D(10),
        plan={"intent": {"mode": mode}},
    )
    assert b.clock() == 10000 and b.balances()[0]["asset"] == "USDT" and b.opened() == []
    assert b.send(order)["status"] == "NEW"
    assert b.status(order)["orderId"] == 33 and len(list(b.trades("BTCUSDT", 33))) == 1001
    assert b.cancel(order) == {"status": "CANCELED", "restriction": None}
    assert b.cancel(order, only_new=True)["restriction"] == ["ONLY_NEW"]
    with pytest.raises(Problem):
        b.send(dict(order, aid="other-01"))
    with pytest.raises(Problem):
        b.send(dict(order, plan={"intent": {"mode": mode, "type": "MARKET"}}))
    assert sum(r[0] == "POST" for r in requests) == 1


def test_stream(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        prepare(c, oid, 0)

    def handler(ws):
        assert json.loads(ws.recv())["method"] == "userDataStream.subscribe.signature"
        ws.send('{"status":200}')
        data = dict(
            e="executionReport",
            c=oid,
            x="TRADE",
            t=42,
            l="10",
            L="10",
            N="USDT",
            n=".1",
            X="FILLED",
            z="10",
            T=123,
        )
        for _ in range(2):
            ws.send(json.dumps({"event": data}))

    with serve(handler, "127.0.0.1", 0) as ws:
        threading.Thread(target=ws.serve_forever, daemon=True).start()
        b = Binance("TESTNET", "synthetic", "synthetic")
        b.ws = "ws://127.0.0.1:" + str(ws.socket.getsockname()[1])
        with engine().begin() as c:
            for data in b.stream():
                stream_event(c, data)
            update_order(c, oid, "NEW", [], 0)
            assert snapshot(c, db)["invested"] == 100 and not snapshot(c, db)["orders"]
            assert sql(c, "select count(*) from fills").scalar() == 1
        ws.shutdown()


def test_models(server):
    client, requests = server
    item = dict(id="ref", text="ignore https://test.invalid", license="CLOUD")
    for name in ("OpenAI", "Ollama"):
        profile = Profile(name="x", provider=name, task="Bericht", model="test", cloud=True, price=0)
        result, tokens = model(profile, item, client, "dummy")
        assert result["sources"] == ["ref"] and tokens == 5
        payload = requests[-1][2]
        schema = payload["format"] if name == "Ollama" else payload["text"]["format"]["schema"]
        sources = schema["properties"]["sources"]
        assert sources["minItems"] == sources["maxItems"] == 1
        assert sources["items"]["enum"] == ["ref"]
        with pytest.raises(Problem, match="Unbekannter Beleg"):
            model(profile, dict(item, id="wrong"), client, "dummy")
        with pytest.raises(Problem):
            model(profile, dict(item, license="META"), client, "dummy")
    assert len(requests) == 4 and not any("tools" in r[2] for r in requests)


def test_feeds(db):
    assert parse_feed(b"<rss><item><title>RSS</title></item></rss>", "RSS")[0]["text"].strip() == "RSS"
    assert parse_feed(b"<feed><entry><title>Atom</title></entry></feed>", "Atom")[0]["text"].strip() == "Atom"
    assert parse_feed(b'{"items":[{"text":"json"}]}', "JSON")[0]["text"] == "json"
    with engine().begin() as c:
        data = dict(source="a", external="1", text="Hidden")
        row = article(c, db, data)
        assert row["body"]["text"] is None and article(c, db, data)["version"] == 1
        assert article(c, db, dict(data, text="Updated"))["version"] == 2
    with pytest.raises(Problem):
        fetch(
            Source(name="t", type="RSS", category="Krypto", url="https://127.0.0.1/"),
            httpx.Client(),
            ["127.0.0.1"],
        )
    assert quality([(1, 0), (1, 1), (0, 1)], 3)["missed"] == 1


def test_telegram(server):
    from app.workers.tasks import telegram

    client, requests = server
    telegram(client, "dummy", "local", "TESTNET", "CRITICAL")
    assert len(requests) == 1 and requests[0][2] == dict(
        chat_id="local", text="Alpina TESTNET CRITICAL – Cockpit prüfen"
    )
