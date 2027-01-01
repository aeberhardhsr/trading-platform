import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from conftest import intent
from websockets.exceptions import ConnectionClosed
from websockets.sync.server import serve

from app.core.db import claim, engine, now, one, sql
from app.integrations.market import complete, history, public
from app.modules.trading.book import reserve


def test_market_reconnect(db):
    epoch = int(now().timestamp() / 3600) * 3600000

    class Rest(BaseHTTPRequestHandler):
        attempt = 0

        def log_message(self, *args):
            pass

        def do_GET(self):
            if "time" in self.path:
                payload = {"serverTime": epoch + 3600000}
            elif "exchangeInfo" in self.path:
                payload = dict(
                    symbols=[
                        dict(
                            status="TRADING",
                            baseAsset="BTC",
                            quoteAsset="USDT",
                            orderTypes=["LIMIT"],
                            filters=[
                                dict(filterType="LOT_SIZE", stepSize=".001", minQty=".001", maxQty="500"),
                                dict(filterType="PRICE_FILTER", tickSize=".01"),
                                dict(filterType="NOTIONAL", minNotional="5"),
                            ],
                        )
                    ]
                )
            elif "bookTicker" in self.path:
                payload = dict(bidPrice="10", askPrice="10", bidQty=100, askQty=100)
            else:
                step = 900000 if "15m" in self.path else 3600000
                payload = [
                    [epoch - i * step, "10", "11", "9", "10", "5", epoch - i * step + step - 1]
                    for i in ([2, 0] if not Rest.attempt else [2, 1, 0])
                ]
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps(payload).encode())

    def stream(ws):
        ws.send(
            json.dumps(
                {
                    "data": {
                        "k": dict(
                            s="BTCUSDT", i="15m", t=epoch + 900000, h="11", l="9", c="10", v="1", x=False
                        )
                    }
                }
            )
        )
        ws.close()

    http = ThreadingHTTPServer(("127.0.0.1", 0), Rest)
    threading.Thread(target=http.serve_forever, daemon=True).start()
    try:
        with serve(stream, "127.0.0.1", 0) as server:
            threading.Thread(target=server.serve_forever, daemon=True).start()
            for i in range(2):
                Rest.attempt = i
                with pytest.raises(ConnectionClosed):
                    public(
                        "TESTNET",
                        ["BTCUSDT"],
                        base=f"http://127.0.0.1:{http.server_port}",
                        stream=f"ws://127.0.0.1:{server.socket.getsockname()[1]}/?streams=",
                    )
                with engine().begin() as c:
                    assert one(c, "select gap from markets")["gap"] and not reserve(c, intent(db))
                    bars = history(c, "BTCUSDT", "15m", now())
                    assert complete(bars, "15m") == bool(i) and len(bars) == i + 2
                    assert not claim(c, ["cycle"]) and sql(c, "select count(*) from orders").scalar() == 0
            server.shutdown()
    finally:
        http.shutdown()
