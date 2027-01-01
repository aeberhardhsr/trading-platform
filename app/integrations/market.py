import json
import random
import time
from datetime import datetime, timedelta, timezone

import httpx
from websockets.sync.client import connect

from app.core.db import account, dec, digest, enc, engine, event, job, one, require, sql
from app.modules.trading.book import pause, snapshot


def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc)


def filters(data):
    f = {x["filterType"]: x for x in data["filters"]}
    lot = f["LOT_SIZE"]
    notional = f.get("NOTIONAL", f.get("MIN_NOTIONAL", {}))
    return dict(
        status=data["status"],
        base=data["baseAsset"],
        quote=data["quoteAsset"],
        types=data["orderTypes"],
        step=lot["stepSize"],
        minQty=lot["minQty"],
        maxQty=lot["maxQty"],
        tick=f["PRICE_FILTER"]["tickSize"],
        minimum=notional["minNotional"],
        maximum=notional.get("maxNotional", "1e18"),
        revision=digest(data),
    )


def quote(c, symbol, data, gap=False):
    old = one(c, "select * from quotes_current where symbol=:s", s=symbol)
    a = account(c, False)
    if not old or old["body"]["revision"] != data["revision"]:
        event(c, a, "market.filters", data, symbol)
    if data["status"] != "TRADING":
        a = account(c)
        holdings = snapshot(c, a)
        event(
            c,
            a,
            "market.halted",
            dict(
                symbol=symbol,
                positions=holdings["positions"],
                orders=[o["id"] for o in holdings["orders"] if o["symbol"] == symbol],
            ),
        )
        pause(c, a, "Handel ausgesetzt – " + symbol, True)
    sql(
        c,
        """insert into markets values(:s,:d,clock_timestamp(),clock_timestamp(),:g)
 on conflict(aid,symbol) do update set body=excluded.body,seen=excluded.seen,filters_at=excluded.filters_at,gap=excluded.gap""",
        s=symbol,
        d=enc(data),
        g=gap,
    )


def candle(c, symbol, frame, stamp, body, historical=False):
    if not body.get("closed"):
        return False
    require(dec(body["close"]) > 0, "Ungültiger Schlusskurs")
    last = one(
        c,
        "select * from candles_current where symbol=:s and frame=:f and stamp=:t order by revision desc limit 1",
        s=symbol,
        f=frame,
        t=stamp,
    )
    if last and last["body"] == body:
        return False
    revision = last["revision"] + 1 if last else 1
    added = sql(
        c,
        "insert into ticks(symbol,frame,stamp,revision,body) values(:s,:f,:t,:r,:b) on conflict do nothing",
        s=symbol,
        f=frame,
        t=stamp,
        r=revision,
        b=enc(body),
    )
    if not added.rowcount:
        return False
    a = account(c, False)
    data = dict(symbol=symbol, frame=frame, stamp=stamp.isoformat(), revision=revision, historical=historical)
    key = digest([a["id"], symbol, frame, stamp])
    event(c, a, "market.candle.closed", data, key)
    if not historical and not last and a["enabled"]:
        job(c, a, "cycle", data, key)
    return True


def history(c, symbol, frame, end, n=501):
    return list(reversed(all_history(c, symbol, frame, end, n)))


def all_history(c, symbol, frame, end, n):
    from app.core.db import allrows

    return allrows(
        c,
        "select distinct on(stamp) stamp,revision,body,seen from candles_current where symbol=:s and frame=:f and stamp<=:t order by stamp desc,revision desc limit :n",
        s=symbol,
        f=frame,
        t=end,
        n=n,
    )


def complete(rows, frame):
    step = timedelta(minutes=15 if frame == "15m" else 60)
    return bool(rows) and all(b["stamp"] - a["stamp"] == step for a, b in zip(rows, rows[1:]))


def backfill(c, s, f, rows, clock):
    for r in rows:
        if r[6] < clock:
            candle(c, s, f, utc(r[0]), dict(high=r[2], low=r[3], close=r[4], volume=r[5], closed=True), True)
    return complete(history(c, s, f, utc(clock)), f)


def subscriptions(c):
    from app.core.db import docs

    a = account(c, False)
    if not a["policy"].get("public"):
        return []
    symbols = {row["body"]["symbol"] for row in docs(c, a, "bots") if row["state"] != "ARCHIVED"}
    return sorted(symbols or {"BTCUSDT", "ETHUSDT"})


def public(mode, symbols, **options):
    with engine(mode).begin() as c:
        run = account(c, False)["id"]
    try:
        return _stream(mode, symbols, **options)
    finally:
        with engine(mode).begin() as c:
            sql(c, "update markets set gap=true where aid=:a", a=run)
            event(c, account(c, False), "market.disconnected", dict(symbols=symbols))


def _stream(
    mode,
    symbols,
    base="https://api.binance.com/api/v3",
    stream="wss://stream.binance.com:9443/stream?streams=",
):
    def get(path, **params):
        r = httpx.get(base + "/" + path, params=params, timeout=8, trust_env=False)
        r.raise_for_status()
        return r.json()

    with engine(mode).begin() as c:
        aid = account(c, False)["id"]
        sql(c, "update markets set gap=true where aid=current_account_id()")
    clock = get("time")["serverTime"]
    drift = time.time() - clock / 1000
    for s in symbols:
        d = filters(get("exchangeInfo", symbol=s)["symbols"][0])
        ticker = get("ticker/bookTicker", symbol=s)
        d.update(
            bid=ticker["bidPrice"],
            ask=ticker["askPrice"],
            drift=str(drift),
            liquidity=min(dec(ticker["bidQty"]), dec(ticker["askQty"])),
        )
        ok = True
        for f in ("15m", "1h"):
            rows = get("klines", symbol=s, interval=f, limit=502)
            with engine(mode).begin() as c:
                require(account(c, False)["id"] == aid, "Kontowechsel")
                ok = backfill(c, s, f, rows, clock) and ok
        with engine(mode).begin() as c:
            require(account(c, False)["id"] == aid, "Kontowechsel")
            quote(c, s, d, not ok)
    channels = "/".join(s.lower() + "@" + k for s in symbols for k in ("bookTicker", "kline_15m", "kline_1h"))
    with connect(stream + channels, ping_interval=20, proxy=None) as ws:
        end = time.time() + 900 + random.random() * 60
        check_at = time.time() + 3
        while time.time() < end:
            if time.time() >= check_at:
                with engine(mode).begin() as c:
                    if subscriptions(c) != symbols:
                        return
                check_at = time.time() + 3
            data = json.loads(ws.recv(timeout=45))["data"]
            with engine(mode).begin() as c:
                if account(c, False)["id"] != aid:
                    return
                if "k" in data:
                    k = data["k"]
                    candle(
                        c,
                        k["s"],
                        k["i"],
                        utc(k["t"]),
                        dict(high=k["h"], low=k["l"], close=k["c"], volume=k["v"], closed=k["x"]),
                    )
                else:
                    changes = dict(
                        bid=data["b"],
                        ask=data["a"],
                        liquidity=min(dec(data["B"]), dec(data["A"])),
                        update=data["u"],
                    )
                    sql(
                        c,
                        "update markets set body=body||cast(:b as jsonb),seen=clock_timestamp() where aid=current_account_id() and symbol=:s",
                        b=enc(changes),
                        s=data["s"],
                    )
