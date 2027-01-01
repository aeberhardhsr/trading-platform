import hashlib
import hmac
import json
import os
import threading
import time
from datetime import timedelta
from decimal import Decimal
from urllib.parse import urlencode

import httpx
from websockets.sync.client import connect

from app.core.db import account, dec, doc, event, now, one, require, secret, sql
from app.integrations.connections import read_connection
from app.modules.operations.release import checks
from app.modules.trading.book import book, limits, pause, pending, prepare, snapshot, update_order


class RateWindow:
    """Shared within the elected execution process per exchange host."""

    def __init__(self):
        self.lock = threading.Lock()
        self.blocked = 0.0
        self.weight = 0
        self.minute = -1
        self.activity: dict[tuple[str, str, str], int] = {}

    def check(self, method, path, key, kind=None):
        with self.lock:
            current = time.time()
            require(current >= self.blocked, "API-Wartezeit", 429)
            if int(current // 60) != self.minute:
                self.minute = int(current // 60)
                self.weight = 0
                self.activity.clear()
            if method == "POST" and kind != "STOP_LOSS_LIMIT":
                require(self.weight < 5500, "API-Reserve", 429)
            endpoint = (key, method, path)
            self.activity[endpoint] = self.activity.get(endpoint, 0) + 1
            self.weight += 1

    def observe(self, r):
        with self.lock:
            self.weight = max(self.weight, int(r.headers.get("x-mbx-used-weight-1m", "0")))
            if r.status_code in (418, 429):
                delay = r.headers.get("retry-after", "60")
                self.blocked = max(
                    self.blocked, time.time() + (max(1, int(delay)) if delay.isdigit() else 60)
                )


class Binance:
    windows: dict[str, RateWindow] = {}

    def __init__(self, mode, key, private, client=None):
        require(mode in ("TESTNET", "LIVE"), "Kein privater PAPER-Zugriff")
        self.mode = mode
        self.base = "https://testnet.binance.vision" if mode == "TESTNET" else "https://api.binance.com"
        self.ws = (
            "wss://ws-api.testnet.binance.vision/ws-api/v3"
            if mode == "TESTNET"
            else "wss://ws-api.binance.com:443/ws-api/v3"
        )
        self.key = key
        self.private = private.encode()
        self.client = client or httpx.Client(timeout=8, trust_env=False)
        self.window = self.windows.setdefault(self.base, RateWindow())
        self.identity = hashlib.sha256(key.encode()).hexdigest()

    def signature(self, query):
        return hmac.new(self.private, query.encode(), hashlib.sha256).hexdigest()

    def call(self, method, path, **params):
        self.window.check(method, path, self.identity, params.get("type"))
        signed = path not in ("time", "exchangeInfo")
        if signed:
            params.update(timestamp=int(time.time() * 1000), recvWindow=5000)
        query = urlencode(params)
        if signed:
            query += "&signature=" + self.signature(query)
        r = self.client.request(
            method,
            self.base + "/api/v3/" + path + "?" + query,
            headers={"X-MBX-APIKEY": self.key} if signed else {},
        )
        self.window.observe(r)
        require(r.status_code == 200, "Börsenantwort " + str(r.status_code), 503)
        return r.json()

    def permissions(self):
        self.window.check("GET", "account/apiRestrictions", self.identity)
        query = urlencode(dict(timestamp=int(time.time() * 1000), recvWindow=5000))
        r = self.client.get(
            self.base + "/sapi/v1/account/apiRestrictions?" + query + "&signature=" + self.signature(query),
            headers={"X-MBX-APIKEY": self.key},
        )
        self.window.observe(r)
        require(r.status_code == 200, "Schlüsselprüfung fehlgeschlagen")
        return r.json()

    def deposits(self, start):
        require(self.mode == "LIVE", "Nur Live-Lesezugriff")
        end = int(time.time() * 1000)
        offset = 0
        while True:
            params = dict(
                coin="USDT",
                status=1,
                startTime=max(start, end - 89 * 86400000),
                endTime=end,
                offset=offset,
                limit=1000,
                timestamp=int(time.time() * 1000),
                recvWindow=5000,
            )
            self.window.check("GET", "capital/deposit", self.identity)
            query = urlencode(params)
            r = self.client.get(
                self.base
                + "/sapi/v1/capital/deposit/hisrec?"
                + query
                + "&signature="
                + self.signature(query),
                headers={"X-MBX-APIKEY": self.key},
            )
            self.window.observe(r)
            require(r.status_code == 200, "Einzahlungen nicht abrufbar", 503)
            rows = r.json()
            yield from rows
            if len(rows) < 1000:
                return
            offset += len(rows)

    def metadata(self, s):
        return self.call("GET", "exchangeInfo", symbol=s)

    def clock(self):
        return self.call("GET", "time")["serverTime"]

    def balances(self):
        return self.call("GET", "account")["balances"]

    def opened(self):
        return self.call("GET", "openOrders")

    def status(self, o):
        return self.call("GET", "order", symbol=o["symbol"], origClientOrderId=o["id"])

    def trades(self, s, order_id):
        cursor = 0
        while True:
            rows = self.call("GET", "myTrades", symbol=s, orderId=order_id, fromId=cursor, limit=1000)
            yield from rows
            if len(rows) < 1000:
                return
            require(rows[-1]["id"] >= cursor, "Cursor ungültig")
            cursor = rows[-1]["id"] + 1

    def cancel(self, o):
        return self.call("DELETE", "order", symbol=o["symbol"], origClientOrderId=o["id"])

    def send(self, o):
        require(
            o["plan"]["intent"]["mode"] == self.mode and o["aid"].startswith(self.mode.lower() + "-"),
            "Falsche Umgebung",
        )
        kind = o["plan"]["intent"].get("type", "LIMIT")
        require(kind == "LIMIT" or (kind == "STOP_LOSS_LIMIT" and o["side"] == "SELL"), "Ordertyp gesperrt")
        term = o["plan"].get("time_in_force", "GTC")
        require(term in ("GTC", "IOC", "FOK") and (kind == "LIMIT" or term == "GTC"), "Gültigkeit gesperrt")
        extra = {"stopPrice": o["plan"]["intent"]["stopPrice"]} if kind != "LIMIT" else {}
        return self.call(
            "POST",
            "order",
            symbol=o["symbol"],
            side=o["side"],
            type=kind,
            timeInForce=term,
            quantity=format(o["qty"], "f"),
            price=format(o["price"], "f"),
            newClientOrderId=o["id"],
            newOrderRespType="FULL",
            **extra,
        )

    def stream(self):
        with connect(self.ws, proxy=None, ping_interval=20) as ws:
            params = dict(apiKey=self.key, timestamp=int(time.time() * 1000))
            params["signature"] = self.signature(urlencode(sorted(params.items())))
            ws.send(
                json.dumps(dict(id="subscribe", method="userDataStream.subscribe.signature", params=params))
            )
            require(json.loads(ws.recv(timeout=10))["status"] == 200, "Stream abgewiesen")
            for message in ws:
                data = json.loads(message).get("event", {})
                if data.get("e") == "executionReport":
                    yield data


def stream_event(c, data):
    oid = data.get("C") or data["c"]
    fills = (
        []
        if data["x"] != "TRADE"
        else [dict(id=data["t"], qty=data["l"], price=data["L"], asset=data["N"] or "USDT", fee=data["n"])]
    )
    update_order(c, oid, data["X"], fills, data["z"], data["T"])


def import_deposits(c, a, actual, entries):
    s = snapshot(c, a)
    accepted: dict[str, Decimal] = {}
    for row in entries:
        if (
            row.get("status") != 1
            or row.get("coin") != "USDT"
            or row.get("walletType") != 0
            or not row.get("id")
        ):
            continue
        ref = "binance-deposit-" + str(row["id"])
        if one(c, "select 1 from ledger where aid=:a and ref=:r", a=a["id"], r=ref):
            continue
        amount = dec(row["amount"])
        require(amount > 0 and accepted.get(ref, amount) == amount, "Widersprüchliche Bewegung")
        accepted[ref] = amount
    if s["cash"] + sum(accepted.values()) != actual:
        return False
    for ref, amount in accepted.items():
        book(c, a, ref, "USDT", amount, "flow", other="external")
    return True


def detect_reset(c, a, uid):
    if a["mode"] != "TESTNET" or not a["policy"].get("uid") or str(uid) == a["policy"]["uid"]:
        return False
    from app.modules.operations.release import new_run

    pause(c, a, "Testnet-Kennung geändert", True)
    new_run(c, a, "Testnet-Reset, neue Bestandsprüfung erforderlich")
    return True


def reconcile(c, broker):
    a = account(c)
    require(a["mode"] == broker.mode, "Kontoverwechslung")
    if a["mode"] == "TESTNET" and detect_reset(c, a, broker.call("GET", "account")["uid"]):
        return False
    orders = pending(c, a)
    external = broker.opened()
    gaps = []
    for o in orders:
        if o["state"] == "RESERVED":
            continue
        info = broker.status(o)
        fills = [
            dict(id=t["id"], price=t["price"], qty=t["qty"], fee=t["commission"], asset=t["commissionAsset"])
            for t in broker.trades(o["symbol"], info["orderId"])
        ]
        update_order(c, o["id"], info["status"], fills, info["executedQty"], info.get("updateTime"))
    for row in external:
        if row["clientOrderId"] not in {o["id"] for o in orders}:
            gaps.append(dict(foreign=row["clientOrderId"]))
    actual = {r["asset"]: dec(r["free"]) + dec(r["locked"]) for r in broker.balances()}
    s = snapshot(c, a)
    if a["mode"] == "LIVE" and actual.get("USDT", 0) > s["cash"] and not gaps:
        opening = sql(c, "select min(created) from ledger where aid=:a and ref='opening'", a=a["id"]).scalar()
        if opening:
            import_deposits(c, a, actual["USDT"], broker.deposits(int(opening.timestamp() * 1000)))
            s = snapshot(c, a)
    expected: dict[str, Decimal] = {}
    for r in s["positions"]:
        expected[r["asset"]] = expected.get(r["asset"], 0) + r["qty"]
    for asset in actual.keys() | expected.keys():
        tolerance = dec(a["policy"].get("tolerance", {}).get(asset, 0))
        if abs(actual.get(asset, 0) - expected.get(asset, 0)) > tolerance:
            gaps.append(
                dict(
                    asset=asset,
                    expected=expected.get(asset, 0),
                    actual=actual.get(asset, 0),
                    tolerance=tolerance,
                )
            )
    if gaps or any(o["state"] in ("UNKNOWN", "SENDING") for o in s["orders"]):
        event(c, a, "reconciliation.failed", dict(gaps=gaps))
        sql(c, "update accounts set sync=null where current_run")
        pause(c, a, "Kontodifferenz", True)
        return False
    sql(c, "update accounts set sync=now() where current_run")
    event(c, a, "reconciliation.ok", dict(count=len(orders)))
    return True


def leader(c):
    # Session-scoped lock. Keep this physical connection checked out until shutdown.
    if not sql(c, "select pg_try_advisory_lock(829714)").scalar():
        return None
    return sql(c, "update accounts set sender=sender+1 where current_run returning sender").scalar()


def virtual(o, d, fraction=1):
    buy = o["side"] == "BUY"
    price = dec(d["ask" if buy else "bid"])
    if d["status"] != "TRADING" or (price > o["price"] if buy else price < o["price"]):
        return []
    qty = min(o["qty"] - o["filled"], dec(d["liquidity"]), o["qty"] * dec(fraction))
    if qty <= 0 or (o["plan"].get("time_in_force") == "FOK" and qty < o["qty"] - o["filled"]):
        return []
    return [
        dict(
            id=o["id"] + str(o["filled"]),
            qty=qty,
            price=price,
            asset="USDT",
            fee=price * qty * dec(o["plan"]["fee"]),
        )
    ]


def execute(c, oid, epoch, broker=None):
    with c.begin():
        o = prepare(c, oid, epoch)
        if o and broker and broker.mode == "LIVE":
            from app.modules.portfolio.analytics import shadow

            shadow(c, account(c), o)
    if not o:
        return
    try:
        if broker:
            data = broker.send(o)
            fills = [
                dict(
                    id=t["tradeId"],
                    qty=t["qty"],
                    price=t["price"],
                    asset=t["commissionAsset"],
                    fee=t["commission"],
                )
                for t in data.get("fills", [])
            ]
            status = data["status"]
            cumulative = data["executedQty"]
        else:
            require(o["aid"].startswith("paper-"), "Broker fehlt")
            with c.begin():
                d = one(c, "select body from quotes_current where symbol=:s", s=o["symbol"])["body"]
                fills = virtual(o, d, ".4" if doc(c, account(c), "demo", "seed") else 1)
            cumulative = sum(t["qty"] for t in fills)
            status = (
                "FILLED"
                if cumulative == o["qty"]
                else "EXPIRED"
                if o["plan"].get("time_in_force") in ("FOK", "IOC")
                else "PARTIALLY_FILLED"
                if fills
                else "NEW"
            )
    except Exception:
        with c.begin():
            update_order(c, oid, "UNKNOWN", [], 0)
        return
    with c.begin():
        update_order(c, oid, status, fills, cumulative)


def credentials(a):
    require(os.getenv("DB_ROLE") == "execution" and os.getenv("ISOLATED") == "0", "Privater Zugang gesperrt")
    saved = read_connection(a["mode"].lower())
    key = saved["api"] if saved else secret(a["mode"].lower() + "-api")
    require(hashlib.sha256(key.encode()).hexdigest() == a["policy"]["fingerprint"], "Schlüssel nicht geprüft")
    return Binance(a["mode"], key, saved["private"] if saved else secret(a["mode"].lower() + "-private"))


def tick(c, epoch, broker=None):
    with c.begin():
        a = account(c)
        if a["mode"] == "PAPER":
            sql(c, "update accounts set sync=now() where current_run")
        elif broker and (not a["sync"] or now() - a["sync"] >= timedelta(seconds=60)):
            reconcile(c, broker)
        elif not broker:
            return
        s = snapshot(c, a)
        if s["equity"] or s["flows"]:
            limits(c, a, s)
        if broker:
            from app.modules.trading.protection import monitor

            monitor(c, a)
        if a["mode"] != "PAPER" and a["enabled"] and checks(a, now()):
            pause(c, a, "Pilotbedingungen verletzt", True)
        ids = []
        for o in s["orders"]:
            if o["state"] == "SENDING":
                update_order(c, o["id"], "UNKNOWN", [], 0)
            if o["state"] == "RESERVED":
                ids.append(o["id"])
            if o["state"] in ("OPEN", "PARTIAL") and not broker and not doc(c, a, "demo", "seed"):
                d = one(c, "select body from quotes_current where symbol=:s", s=o["symbol"])
                fills = virtual(o, d["body"])
                if fills:
                    update_order(c, o["id"], "PARTIALLY_FILLED", fills, o["filled"] + fills[0]["qty"])
    for oid in ids:
        execute(c, oid, epoch, broker)
