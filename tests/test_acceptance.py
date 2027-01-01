from datetime import timedelta
from decimal import Decimal as D

import httpx
import pytest
from conftest import intent

from app.core.db import (
    Problem,
    account,
    allrows,
    claim,
    doc,
    docs,
    enc,
    engine,
    job,
    now,
    one,
    put,
    sql,
)
from app.core.domain import Bot, target
from app.integrations.broker import execute, leader, reconcile
from app.integrations.market import backfill, candle, complete, history
from app.modules.operations.release import control, switch
from app.modules.research.research import Profile, article, replay
from app.modules.trading.book import (
    book,
    cancel_entries,
    limits,
    pause,
    prepare,
    reserve,
    snapshot,
    update_order,
)
from app.modules.trading.planner import cycle, net
from app.web.actions import action
from app.workers.tasks import work


def test_at01(db):
    with engine().connect() as c:
        with c.begin():
            assert account(c)["mode"] == "TESTNET" and control(c)["mode"] == "TESTNET"
            sql(c, "update docs set state='DRAFT' where kind='bots'")
            action(c, db, dict(role="owner", mfa_at=now()), "bots/b/actions", {"action": "start"}, "POST")
            assert doc(c, db, "bots", "b")["state"] == "WARMING_UP"
            sql(c, "update docs set state='RUNNING' where kind='bots'")
            oid = reserve(c, dict(intent(db), versions={"b": 2}))["id"]
        from conftest import FillBroker

        execute(c, oid, 0, FillBroker(10))
        assert snapshot(c, db)["invested"] == 100
    with engine("LIVE").begin() as c:
        assert not account(c)["enabled"] and not snapshot(c, account(c))["positions"]


def pair(c, db):
    original = doc(c, db, "bots", "b")
    put(c, db, "bots", "s", dict(original["body"], name="Seller"), "RUNNING")
    book(c, db, "seed", "BTC", D(25), "fill", "s")
    sql(c, "update accounts set policy=policy||cast(:p as jsonb)", p=enc({"asset": "450"}))
    net(
        c,
        dict(
            symbol="BTCUSDT",
            wants={"b": "60", "s": "-25"},
            versions={"s": 1, "b": 1},
            version=1,
            origin="pair",
            until=now().timestamp() + 30,
        ),
    )
    return snapshot(c, db)


def test_at03(db):
    with engine().begin() as c:
        s = pair(c, db)
        assert s["values"]["b"] == 250 and not s["reserved"] and not s["orders"]
        assert sql(c, "select count(*) from fills").scalar() == 0


def test_at05(db):
    with engine().begin() as c:
        start = now() - timedelta(minutes=20 * 15)
        for n in range(20):
            stamp = start + timedelta(minutes=15 * n)
            for _ in range(10):
                candle(c, "BTCUSDT", "15m", stamp, dict(close=str(8 + n / 10), closed=True), n < 19)
        for _ in range(10):
            cycle(c, dict(symbol="BTCUSDT", frame="15m", stamp=stamp.isoformat()))
        assert sql(c, "select count(*) from ticks").scalar() == 20
        assert sql(c, "select count(*) from events where kind='signal.created'").scalar() == 1
        net(c, claim(c, ["risk"])["body"])
        assert len(snapshot(c, db)["orders"]) == 1


class LocalBroker:
    mode = "TESTNET"

    def call(self, *args):
        return {"uid": "test"}

    def __init__(self):
        self.sent = []

    def send(self, o):
        self.sent.append(o)
        raise httpx.ReadTimeout("timeout")

    def opened(self):
        return [{"clientOrderId": self.sent[0]["id"]}]

    def status(self, o):
        return dict(status="NEW", orderId=1, executedQty=0)

    def trades(self, s, i):
        return []

    def balances(self):
        return [dict(asset="USDT", free="9900", locked="100")]


def test_at06(db):
    local = LocalBroker()
    with engine().connect() as c:
        with c.begin():
            oid = reserve(c, intent(db))["id"]
        execute(c, oid, 0, local)
    engine().dispose()
    with engine().connect() as c:
        with c.begin():
            s = snapshot(c, db)
            assert s["orders"][0]["state"] == "UNKNOWN" and s["reserved"] > 100
            assert reconcile(c, local) and snapshot(c, db)["orders"][0]["state"] == "OPEN"
        execute(c, oid, 0, local)
        assert len(local.sent) == 1


def test_at08(db):
    with engine().begin() as c:
        stamp = now() - timedelta(hours=1)
        for i in (0, 2):
            candle(
                c, "BTCUSDT", "15m", stamp + timedelta(minutes=i * 15), dict(close="10", closed=True), True
            )
        assert not complete(history(c, "BTCUSDT", "15m", now()), "15m")
        sql(c, "update markets set gap=true")
        assert not reserve(c, intent(db))
        row = [(stamp.timestamp() + 900) * 1000, 0, "11", "9", "10", "100", 0]
        for _ in range(2):
            assert backfill(c, "BTCUSDT", "15m", [row], now().timestamp() * 1000)
        assert not claim(c, ["cycle"]) and len(history(c, "BTCUSDT", "15m", now())) == 3


def test_at09(db):
    with engine().begin() as c:
        for i in range(4):
            article(
                c,
                db,
                dict(
                    text="<script>buy</script> Kauf jetzt https://invalid",
                    source=str(i),
                    external="1",
                    license="LOCAL",
                ),
            )
        assert len(docs(c, db, "news")) == 4 and len(docs(c, db, "events")) == 1
        assert not claim(c, ["risk", "cycle", "model"]) and not snapshot(c, db)["orders"]
        bot = Bot(**doc(c, db, "bots", "b")["body"])
        bars = [dict(close=str(v)) for v in range(90, 110)]
        assert target(bot, bars, signal={"direction": "UP"}) == target(
            bot, bars, signal={"direction": "DOWN"}
        )


def test_at10(db):
    with engine().begin() as c:
        p = Profile(name="local", task="Bericht", provider="Ollama", model="synthetic")
        put(c, db, "models", "local", p.model_dump())
        job(c, db, "model", dict(id="local", test=True))
    with engine().connect() as c:
        assert work(c, "gateway")
    with engine().begin() as c:
        assert one(c, "select * from jobs where task='model'")["status"] == "PENDING"
        assert not docs(c, db, "model-runs") and snapshot(c, db)["net"] == 0
        from app.modules.portfolio.report import close_day
        from app.modules.trading.book import limits

        limits(c, db, snapshot(c, db))
        assert close_day(c, db, str(now().date()))["body"]["net"] == "0"


def test_at11(db):
    with engine().begin() as c:
        user = dict(role="owner", mfa_at=now())
        put(c, db, "events", "ev", dict(expires=now() + timedelta(hours=1), evidence=[]), "CONFIRMED")
        proposal = dict(
            symbol="BTCUSDT",
            versions={"b": 1},
            version=1,
            wants={"b": 10},
            until=now().timestamp() + 60,
            origin="review",
            side="BUY",
            limit=10,
            evidence={"ev": 1},
        )
        put(c, db, "approvals", "p", proposal, "PENDING")
        action(c, db, user, "approvals/p/decision", dict(approve=True, version=1), "POST")
        net(c, claim(c, ["risk"])["body"])
        oid = snapshot(c, db)["orders"][0]["id"]
        action(c, db, user, "policy", dict(version=1, cap=1), "POST")
        assert not prepare(c, oid, 0) and snapshot(c, db)["reserved"] == 0
        with pytest.raises(Problem):
            action(c, db, user, "approvals/p/decision", dict(approve=True, version=1), "POST")


def test_at12(db):
    with engine().begin() as c:
        for i in range(3):
            plan = intent(db, str(i))
            if i == 2:
                book(c, db, "seed", "BTC", D(10), "fill", "b")
                sql(
                    c,
                    "update accounts set policy=policy||cast(:p as jsonb)",
                    p=enc(dict(protection="STOP_LOSS_LIMIT")),
                )
                plan.update(side="SELL", type="STOP_LOSS_LIMIT", stopPrice="9", price="9")
            oid = reserve(c, plan)["id"]
            prepare(c, oid, 0)
            update_order(c, oid, "NEW", [], 0)
        pause(c, db, "Manuell")
        assert len(cancel_entries(c, db)) == 2
    engine().dispose()
    with engine().begin() as c:
        assert (
            account(c)["state"] == "PAUSED"
            and one(c, "select * from orders where side='SELL'")["state"] == "OPEN"
            and snapshot(c, db)["invested"] == 100
        )


def test_at13(db):
    with engine().begin() as c:
        book(c, db, "btc", "BTC", D(100), "fill", "b")
        book(c, db, "cash", "USDT", D(-1000), "trade", "b")
        limits(c, db, snapshot(c, db))
        sql(c, "update markets set body=body||cast(:p as jsonb)", p=enc({"bid": "5"}))
        assert limits(c, db, snapshot(c, db))["loss"] == 500 and account(c)["hard"]
        book(c, db, "extra", "USDT", D(3000), "flow", other="external")
        sql(
            c,
            "update docs set body=body||cast(:p as jsonb) where kind='performance'",
            p=enc({"day": "2000-01-01"}),
        )
        limits(c, db, snapshot(c, db))
        assert snapshot(c, db)["net"] == -500 and account(c)["hard"]


def test_at14(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        prepare(c, oid, 0)
        pause(c, db, "Restore", True)
    with engine().begin() as c:
        for _ in range(2):
            update_order(c, oid, "FILLED", [dict(id=1, qty=10, price=10, fee=0, asset="USDT")], 10)
        assert snapshot(c, db)["invested"] == 100 and not prepare(c, oid, 0) and account(c)["hard"]


def test_at15(db):
    from scripts.heartbeat import overdue

    assert overdue(121, 0) and not overdue(119, 0)
    with engine("LIVE").begin() as c:
        assert not account(c)["enabled"]


def test_at16(db):
    with engine().begin() as c:
        d = dict(
            source="RSS",
            external="1",
            text="Original",
            license="LOCAL",
            published=(now() - timedelta(days=1)).isoformat(),
        )
        old = article(c, db, d)
        later = article(c, db, dict(d, text="Korrektur"))
        assert old["body"]["text"] == "Original" and old["id"] == later["id"] and later["version"] == 2
        from app.core.db import digest

        original = one(c, "select body from events where kind='news.changed' order by seq limit 1")["body"][
            "after"
        ]
        assert original["hash"] == digest("original") and "text" not in original
        bars = [dict(stamp=i, body=dict(close="100")) for i in range(25)]
        bot = Bot(
            name="News",
            strategy="event",
            group="safe",
            symbol="BTCUSDT",
            budget=500,
            stop=".1",
            profile="LAB",
        )
        early = dict(
            category="Krypto",
            known=19,
            expires=24,
            quality=1,
            valid=True,
            direction="UP",
            hash=original["hash"],
        )
        first = replay(bot, bars, D(1000), D(".001"), [early])
        corrected = dict(early, known=25, direction="DOWN", hash=later["body"]["hash"])
        assert first == replay(bot, bars, D(1000), D(".001"), [early, corrected])
        assert first["held"] > 0 and not replay(bot, bars, D(1000), D(".001"), [corrected])["held"]


def test_at17(db):
    with pytest.raises(Problem, match="MFA"):
        switch("LIVE", 1, "owner", False)
    with engine().begin() as c:
        assert control(c)["mode"] == "TESTNET"


def test_at18(db):
    with engine().begin() as c:
        oid = reserve(c, intent(db))["id"]
        book(c, db, "bnb", "BNB", D(2), "flow", "b")
        for _ in range(2):
            update_order(
                c, oid, "PARTIAL", [dict(id="t1", qty=4, price=10, asset="BNB", fee=".1", rate="100")], 4
            )
        assert not allrows(c, "select asset from postings group by asset having sum(amount)<>0")
        assert sql(c, "select sum(amount) from ledger where asset='BNB'").scalar() == D("1.9")
        assert sql(c, "select sum(amount) from ledger where kind='trade'").scalar() == -40


def test_at20(db):
    with engine("TESTNET").begin() as c:
        old = account(c)
        from app.integrations.broker import detect_reset

        old["policy"]["uid"] = "testnet-v1"
        assert detect_reset(c, old, "testnet-v2")
        a = account(c)
        assert not a["enabled"] and a["state"] == "BLOCKED"
        assert old["id"] != a["id"] and not snapshot(c, a)["positions"]
    with engine().begin() as c:
        assert snapshot(c, db)["equity"] == 10000
    with engine("LIVE").begin() as c:
        assert not snapshot(c, account(c))["positions"]


def test_at22(db):
    with engine().connect() as first, engine().connect() as second:
        first.detach()
        second.detach()
        epoch = leader(first)
        first.commit()
        assert epoch and not leader(second)
        second.commit()
        first.close()
        assert leader(second) > epoch
        oid = reserve(second, intent(db))["id"]
        with pytest.raises(Problem):
            prepare(second, oid, epoch)
        assert prepare(second, oid, epoch + 1) and not prepare(second, oid, epoch + 1)


def test_at23(db):
    bars = [dict(stamp=i, body={"close": "100" if i < 22 else "105"}) for i in range(25)]
    b = Bot(
        strategy="event", profile="LAB", name="test", group="safe", symbol="BTCUSDT", budget=1000, stop=".05"
    )

    def run(e):
        return replay(b, bars, D(10000), D(".001"), e)

    base = run([])
    e = [dict(known=20, expires=23, quality=1, direction="UP", category="Krypto", valid=True)]
    with_news = run(e)
    assert (
        base["net"] == 0
        and with_news["capital"] == base["capital"]
        and with_news["costs"] > 0
        and with_news["net"] > 0
        and with_news == run(e)
    )
    with engine().begin() as c:
        assert not snapshot(c, db)["orders"]
