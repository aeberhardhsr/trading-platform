"""Classify documented external cash flows. Never modify original journal rows."""

from decimal import Decimal

from pydantic import Field

from app.core.db import dec, event, job, one, require
from app.core.domain import Strict
from app.modules.trading.book import book, pending, snapshot


class CashEvidence(Strict):
    discrepancy: str = Field(min_length=1)
    asset: str = Field(pattern="^USDT$")
    delta: Decimal
    document: str = Field(pattern="^[A-Za-z0-9._/-]{4,100}$")
    reason: str = Field(min_length=8, max_length=300)
    confirm: str


def check(c, a, data):
    p = CashEvidence(**data)
    require(
        a["hard"] and not a["sync"] and p.confirm == a["id"],
        "Gesperrtes Konto und Bestätigung erforderlich",
        409,
    )
    require(not pending(c, a), "Zuerst alle Aufträge abgleichen", 409)
    last = one(
        c,
        "select id,body from events where aid=:a and kind='reconciliation.failed' order by seq desc limit 1",
        a=a["id"],
    )
    require(last and last["id"] == p.discrepancy, "Neue Differenz, Ansicht aktualisieren", 409)
    gaps = last["body"]["gaps"]
    require(
        len(gaps) == 1 and gaps[0].get("asset") == p.asset,
        "Nur isolierte externe USDT-Bewegungen zulässig",
        409,
    )
    gap = gaps[0]
    require(
        p.delta != 0
        and dec(gap["actual"]) - dec(gap["expected"]) == p.delta
        and snapshot(c, a)["cash"] == dec(gap["expected"]),
        "Saldo oder Betrag geändert",
        409,
    )
    return p


def request_cash_review(c, a, user, data):
    p = check(c, a, data)
    return {"id": job(c, a, "sync", dict(correction=p.model_dump(), actor=user["name"]))}


def apply_cash_review(c, a, broker, data):
    from app.integrations.broker import reconcile

    p = check(c, a, data["correction"])
    require(
        broker and broker.mode == a["mode"] and not broker.opened(),
        "Externer Abgleich fehlt oder offene Order",
        409,
    )
    actual = sum(dec(row["free"]) for row in broker.balances() if row["asset"] == "USDT")
    require(actual == snapshot(c, a)["cash"] + p.delta, "Aktueller Börsensaldo abweichend", 409)
    ref = "external-evidence-" + p.document
    require(book(c, a, ref, p.asset, p.delta, "flow", other="external"), "Beleg bereits verbucht", 409)
    event(c, a, "correction.booked", p.model_dump(), ref, data["actor"])
    require(reconcile(c, broker), "Differenz nach Korrektur, Änderung verworfen", 409)
    return dict(reference=ref, blocked=True)
