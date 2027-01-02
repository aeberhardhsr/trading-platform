import json
from datetime import datetime, timedelta, timezone

import httpx
import pytest
from pydantic import ValidationError

from app.core.db import Problem, doc, engine, now, put, sql
from app.core.domain import Bot
from app.core.intervals import FRAMES, close_time
from app.integrations import market
from app.modules.research.lab import dataset
from app.modules.trading.planner import cycle
from app.web.forms import describe


def test_binance_intervals():
    expected = "1s 1m 3m 5m 15m 30m 1h 2h 4h 6h 8h 12h 1d 3d 1w 1M".split()
    field = next(f for f in describe("bots", [], []) if f["name"] == "frame")
    assert list(field["options"]) == list(FRAMES) == expected
    assert field["options"]["15m"] == "15 Min."
    assert field["options"]["1M"] == "1 Monat"
    assert all(code not in label for code, label in field["options"].items())
    assert field["value"] == "15m"
    args = dict(name="Test", strategy="trend", group="safe", symbol="BTCUSDT", budget=100, stop=".05")
    for frame in expected:
        assert Bot(**args, frame=frame).frame == frame
    for frame in ("30s", "1H", "2m", "1mo"):
        with pytest.raises(ValidationError):
            Bot(**args, frame=frame)
    start = datetime(2024, 2, 1, tzinfo=timezone.utc)
    seconds = [
        1,
        60,
        180,
        300,
        900,
        1800,
        3600,
        7200,
        14400,
        21600,
        28800,
        43200,
        86400,
        259200,
        604800,
        2505600,
    ]
    for frame, duration in zip(expected, seconds, strict=True):
        end = start + timedelta(seconds=duration)
        assert close_time(start, frame) == end
        assert market.complete([dict(stamp=start), dict(stamp=end)], frame)
        assert not market.complete([dict(stamp=start), dict(stamp=end + timedelta(seconds=1))], frame)
    assert close_time(start.replace(month=12), "1M") == start.replace(year=2025, month=1)
    with pytest.raises(Problem):
        close_time(start, "30s")


def test_monthly_dataset(db):
    with engine().begin() as c:
        bot = Bot(**dict(doc(c, db, "bots", "b")["body"], frame="1M"))
        start = datetime(2024, 1, 1, tzinfo=timezone.utc)
        for month in (1, 2, 3):
            market.candle(
                c, bot.symbol, bot.frame, start.replace(month=month), dict(close=10, closed=True), True
            )
        sql(c, "update ticks set seen=stamp")
        bars, _ = dataset(c, db, bot, start.replace(month=3, day=15))
        assert [row["stamp"] for row in bars] == [start.replace(month=m).isoformat() for m in (2, 3)]


def test_second_cycle(db, monkeypatch):
    instant = now().replace(microsecond=0)
    monkeypatch.setattr("app.modules.trading.planner.now", lambda: instant)
    with engine().begin() as c:
        bot = doc(c, db, "bots", "b")
        assert not market.needs_second_cycles(c, db)
        market.candle(c, "BTCUSDT", "1s", instant - timedelta(seconds=22), dict(close="8", closed=True))
        assert not sql(c, "select 1 from jobs where task='cycle'").scalar()
        put(c, db, "bots", "fast", dict(bot["body"], name="Sekundenbot", frame="1s"), "RUNNING")
        assert market.needs_second_cycles(c, db) and not market.needs_second_cycles(c, db, "ETHUSDT")
        for i in range(21):
            stamp = instant - timedelta(seconds=21 - i)
            market.candle(c, "BTCUSDT", "1s", stamp, dict(close=str(8 + i / 10), closed=True), True)
        for age in (2, 1, 1):
            cycle(c, dict(symbol="BTCUSDT", frame="1s", stamp=(instant - timedelta(seconds=age)).isoformat()))
        signal = sql(c, "select body from events where kind='signal.created'").scalar_one()
        assert signal["bot"] == "fast"
        assert datetime.fromisoformat(signal["valid_until"]) == instant + timedelta(seconds=1)
        assert sql(c, "select count(*) from docs where kind='targets'").scalar() == 1


def test_stream_loads_only_requested_intervals_and_recovers_missing_seconds(db, monkeypatch):
    with engine().begin() as c:
        bot = doc(c, db, "bots", "b")
        for i, frame in enumerate(["1s", "1M", "1m", "30m"]):
            put(
                c,
                db,
                "bots",
                frame,
                dict(bot["body"], name=f"Bot {i}", frame=frame),
                "ARCHIVED" if frame == "30m" else "RUNNING",
            )
        assert market.subscription_plan(c, db) == {"BTCUSDT": ("1s", "1m", "15m", "1h", "1M")}
    epoch = 1704067200000
    calls = []

    def get(url, params, **kwargs):
        if url.endswith("/time"):
            body = {"serverTime": epoch + 1000}
        elif url.endswith("/exchangeInfo"):
            body = dict(symbols=[{}])
        elif url.endswith("/bookTicker"):
            body = dict(bidPrice="9", askPrice="10", bidQty="5", askQty="5")
        else:
            calls.append(params)
            t = params.get("startTime", epoch)
            body = [[t, 0, "11", "9", "10", "5", t + 999]] if params["interval"] == "1s" else []
        return httpx.Response(200, json=body, request=httpx.Request("GET", url))

    monkeypatch.setattr(market.httpx, "get", get)
    monkeypatch.setattr(market, "filters", lambda _: dict(status="TRADING", revision="1"))

    class Socket:
        def __enter__(self):
            self.messages = iter([False, True, True])
            return self

        def __exit__(self, *args):
            pass

        def recv(self, **kwargs):
            k = dict(s="BTCUSDT", i="1s", t=epoch + 2000, h="11", l="9", c="10", v="5", x=next(self.messages))
            return json.dumps(dict(data=dict(k=k)))

    def connect(url, **kwargs):
        assert "btcusdt@kline_1M" in url and "btcusdt@kline_1m" in url and "btcusdt@kline_1s" in url
        assert "kline_30m" not in url
        return Socket()

    monkeypatch.setattr(market, "connect", connect)
    with pytest.raises(StopIteration):
        market.public("TESTNET", ["BTCUSDT"])
    assert [p["interval"] for p in calls] == ["1s", "1m", "15m", "1h", "1M", "1s"]
    assert calls[-1]["startTime"] == epoch + 1000 and calls[-1]["endTime"] == epoch + 1999
    with engine().begin() as c:
        bars = market.history(c, "BTCUSDT", "1s", now())
        assert len(bars) == 3 and market.complete(bars, "1s")
        job = sql(c, "select body from jobs where task='cycle'").scalar_one()
        assert job["stamp"] == market.utc(epoch + 2000).isoformat()
