from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, Field

from app.core.db import dec, doc, now, put, require, uid
from app.core.domain import Strict


class Proposal(Strict):
    bot: str
    side: Literal["BUY", "SELL"]
    quantity: Decimal = Field(gt=0)
    price: Decimal = Field(gt=0)
    expires: AwareDatetime
    sources: list[str] = Field(min_length=1)
    uncertainty: str = Field(min_length=3, max_length=240)


def validate_sources(c, a, refs):
    require(refs, "Keine Belege")
    for ref, version in refs.items():
        r = doc(c, a, "events", ref)
        require(
            r
            and r["version"] == version
            and r["state"] == "CONFIRMED"
            and datetime.fromisoformat(r["body"]["expires"]) > now(),
            "Beleg ungültig oder abgelaufen",
        )
        for item in r["body"]["evidence"]:
            key, v = item.split(".")
            current = doc(c, a, "news", key)
            require(
                current and current["version"] == int(v) and current["state"] == "ACTIVE",
                "Quelle korrigiert oder widerrufen",
            )


def propose(c, a, data):
    p = Proposal(**data)
    b = doc(c, a, "bots", p.bot)
    require(
        b and b["body"]["profile"] == "REVIEW" and b["state"] in ("RUNNING", "WARMING_UP"),
        "Nur aktiver REVIEW-Bot",
    )
    require(p.expires > now(), "Vorschlag abgelaufen")
    refs = {r: (doc(c, a, "events", r) or {}).get("version") for r in p.sources}
    validate_sources(c, a, refs)
    key = uid()
    fee = p.price * p.quantity * dec(a["policy"]["fee"])
    sign = 1 if p.side == "BUY" else -1
    payload = dict(
        symbol=b["body"]["symbol"],
        versions={p.bot: b["version"]},
        version=a["version"],
        origin=key,
        until=p.expires.timestamp(),
        expires=p.expires,
        evidence=refs,
        side=p.side,
        wants={p.bot: p.quantity * sign},
        limit=p.price,
        fees=fee,
        impact=p.price * p.quantity * sign + fee,
        uncertainty=p.uncertainty,
    )
    return put(c, a, "approvals", key, payload, "PENDING")


def recheck(c, a, intent):
    approval = doc(c, a, "approvals", intent["review"])
    require(approval and approval["state"] == "ACCEPTED", "Keine Einzelbestätigung")
    data = approval["body"]
    require(
        data["until"] > now().timestamp()
        and data["version"] == a["version"]
        and intent["side"] == data["side"]
        and dec(intent["price"]) == dec(data["limit"])
        and intent["symbol"] == data["symbol"]
        and intent["versions"] == data["versions"],
        "Bestätigung verändert",
    )
    require(
        {k: abs(dec(q)) for k, q in data["wants"].items()} == {k: dec(q) for k, q in intent["parts"].items()},
        "Bestätigte Menge weicht ab",
    )
    validate_sources(c, a, data["evidence"])
