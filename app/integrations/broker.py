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

from app.core.db import Problem, account, allrows, dec, event, now, one, require, sql
from app.integrations.connections import read_connection
from app.modules.operations.release import checks
from app.modules.trading.book import (
    book,
    limits,
    pause,
    pending,
    prepare,
    snapshot,
    update_order,
    verify_plan,
    void,
)
from app.modules.trading.protection import monitor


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
        require(mode in ("TESTNET", "LIVE"), "Unbekannte Börsenumgebung")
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

    def cancel(self, o, *, only_new=False):
        options = {"cancelRestrictions": "ONLY_NEW"} if only_new else {}
        return self.call("DELETE", "order", symbol=o["symbol"], origClientOrderId=o["id"], **options)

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
    expected = {symbol: dec(qty) for symbol, qty in a["policy"].get("baseline", {}).items()}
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


def verify_connection(c, a, broker):
    require(broker.mode == a["mode"], "Kontoverwechslung")
    p = a["policy"]
    info = broker.call("GET", "account")
    require(
        info.get("uid") is not None
        and str(info["uid"]) == p.get("uid", str(info["uid"]))
        and info["canTrade"]
        and info["accountType"] == "SPOT",
        "Falsches Konto oder fehlende Spot-Rechte",
    )
    if a["mode"] == "LIVE":
        rights = broker.permissions()
        require(
            rights.get("ipRestrict")
            and rights.get("enableSpotAndMarginTrading")
            and not any(
                rights.get(k, True)
                for k in (
                    "enableWithdrawals",
                    "enableInternalTransfer",
                    "enableMargin",
                    "enableFutures",
                    "permitsUniversalTransfer",
                )
            ),
            "Schlüsselrechte nicht zulässig",
        )
    if not one(c, "select 1 from ledger where aid=:a", a=a["id"]):
        actual = sum((dec(r["free"]) for r in info["balances"] if r["asset"] == "USDT"), Decimal(0))
        book(c, a, "opening", "USDT", actual, "flow", other="external")
        # Testnet supplies unrelated starting assets. Track those separately from bot holdings.
        if a["mode"] == "TESTNET":
            p["baseline"] = {
                r["asset"]: str(dec(r["free"]))
                for r in info["balances"]
                if r["asset"] != "USDT" and dec(r["free"])
            }
    p["uid"] = str(info["uid"])
    sql(c, "update accounts set policy=:p where current_run", p=json.dumps(p))
    event(c, a, "access.verified", dict(mode=a["mode"]))


def replace_stops(c, oid, epoch, broker):
    a = account(c)
    require(epoch == a["sender"] and broker.mode == a["mode"], "Sender oder Umgebung geändert")
    o = one(
        c, "select * from orders where aid=:a and id=:i and state='RELEASING' for update", a=a["id"], i=oid
    )
    if not o:
        return False
    try:
        verify_plan(c, a, o, now(), staging=True)
    except Problem as exc:
        void(c, a, o, str(exc))
        return False
    for stop_id in o["plan"]["release"]:
        stop = one(c, "select * from orders where aid=:a and id=:i for update", a=a["id"], i=stop_id)
        if now() >= o["expires"]:
            void(c, a, o, "Signal abgelaufen")
            monitor(c, a)
            return False
        try:
            response = broker.cancel(stop, only_new=True)
            require(
                response["symbol"] == o["symbol"]
                and response["origClientOrderId"] == stop_id
                and response["status"] == "CANCELED"
                and dec(response["executedQty"]) == 0,
                "Schutzstorno unbestätigt",
            )
        except Exception:
            void(c, a, o, "Schutzstorno unbestätigt")
            sql(c, "update accounts set sync=null where current_run")
            update_order(c, stop_id, "UNKNOWN", [], 0)
            return False
        update_order(c, stop_id, "CANCELED", [], 0, replacing=True)
    sql(c, "update orders set state='RESERVED',reserved=qty where id=:i", i=oid)
    event(c, a, "order.stops.released", dict(stops=o["plan"]["release"]), oid)
    return True


def execute(c, oid, epoch, broker, *, staged=False):
    require(broker, "Broker fehlt")
    if staged:
        # Persist the attempt before sending any cancellation. Never replay it on restart.
        with c.begin():
            a = account(c)
            require(epoch == a["sender"] and broker.mode == a["mode"], "Sender oder Umgebung geändert")
            if not one(
                c,
                """update orders set state='RELEASING' where aid=:a and id=:i
                       and state='WAITING_STOP' returning id""",
                a=a["id"],
                i=oid,
            ):
                return
    with c.begin():
        if staged and not replace_stops(c, oid, epoch, broker):
            return
        o = prepare(c, oid, epoch)
        if o and broker.mode == "LIVE":
            from app.modules.portfolio.analytics import shadow

            shadow(c, account(c), o)
    if not o:
        return
    try:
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
    except Exception:
        with c.begin():
            update_order(c, oid, "UNKNOWN", [], 0)
        return
    with c.begin():
        update_order(c, oid, status, fills, cumulative)


def credentials(a):
    require(os.getenv("DB_ROLE") == "execution" and os.getenv("ISOLATED") == "0", "Privater Zugang gesperrt")
    saved = read_connection(a["mode"].lower(), a["policy"]["connection_version"])
    require(saved, "Verbindung fehlt")
    key = saved["api"]
    require(hashlib.sha256(key.encode()).hexdigest() == a["policy"]["fingerprint"], "Schlüssel nicht geprüft")
    return Binance(a["mode"], key, saved["private"])


def tick(c, epoch, broker=None):
    with c.begin():
        a = account(c)
        if not broker or epoch != a["sender"]:
            return
        staged = []
        for o in allrows(
            c,
            """select * from orders where aid=:a and state in ('RELEASING','WAITING_STOP')
                            order by created""",
            a=a["id"],
        ):
            if o["state"] == "RELEASING":
                void(c, a, o, "Schutzstorno unterbrochen")
                pause(c, a, "Schutzstorno unterbrochen", True)
                sql(c, "update accounts set sync=null where current_run")
                return
            staged.append(o["id"])
        if not a["sync"] or now() - a["sync"] >= timedelta(seconds=60):
            if not reconcile(c, broker):
                return
            a = account(c)
        s = snapshot(c, a)
        if s["equity"] or s["flows"]:
            limits(c, a, s)
        monitor(c, a)
        if a["enabled"] and a["state"] == "READY" and checks(a, now()):
            pause(c, a, "Kontoprüfung fehlgeschlagen", True)
        ids = []
        for o in s["orders"]:
            if o["state"] == "SENDING":
                update_order(c, o["id"], "UNKNOWN", [], 0)
            if o["state"] == "RESERVED":
                ids.append(o["id"])
    for oid in staged:
        execute(c, oid, epoch, broker, staged=True)
    for oid in ids:
        execute(c, oid, epoch, broker)
