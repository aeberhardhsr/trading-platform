from datetime import datetime
from typing import Literal

from pydantic import Field

from app.core.db import allrows, dec, doc, job, now, put, require
from app.core.domain import Strict
from app.modules.research.research import quality


class Evaluation(Strict):
    version: int
    reason: str = Field(min_length=3)
    state: Literal["CONFIRMED", "UNCONFIRMED", "RETRACTED", "DISPUTED", "EXPIRED"]
    direction: Literal["UP", "DOWN", "UNKNOWN"]
    asset: str = Field(pattern=r"^(UNRESOLVED|[A-Z0-9]{2,12})$")
    evidence: list[str] = Field(min_length=1)
    counter: list[str] = Field(default_factory=list)
    relevance: float = Field(ge=0, le=1)
    sentiment: float = Field(ge=-1, le=1)
    relevant: bool
    critical: bool = False


def evaluate(c, a, key, data, actor):
    p = Evaluation(**data)
    r = doc(c, a, "events", key)
    require(r and p.version == r["version"], "Ereignisversion geändert", 409)
    origins = set()
    official = False
    for ref in p.evidence + p.counter:
        k, v = ref.rsplit(".", 1)
        row = doc(c, a, "news", k)
        require(
            row and row["version"] == int(v) and row["created"] <= now(), "Unbekannter oder veralteter Beleg"
        )
        if ref in p.evidence:
            origins.add(row["body"]["hash"])
            source = doc(c, a, "sources", row["body"]["source"])
            official = official or bool(source and source["body"].get("official"))
    if p.state == "CONFIRMED":
        require(datetime.fromisoformat(r["body"]["expires"]) > now(), "Ereignis abgelaufen")
        require(official or len(origins) >= 2, "Unabhängige Belege fehlen")
        require(not p.counter, "Widerspruch zuerst klären")
    if p.state == "DISPUTED":
        require(p.counter, "Gegenbeleg fehlt")
    result = dict(
        r["body"],
        **p.model_dump(exclude={"version", "state", "relevant"}),
        origins=sorted(origins),
        analyst=actor,
        analysed=now(),
        quality=min(1, len(origins) / 2),
    )
    put(
        c,
        a,
        "labels",
        key + "-" + str(p.version),
        dict(
            truth=p.relevant,
            critical=p.critical,
            predicted=r["state"] == "CONFIRMED",
            version=p.version,
            formula="v1",
        ),
    )
    return put(c, a, "events", key, result, p.state, p.version)


def report(c, a):
    rows = allrows(c, "select body from docs where aid=:a and kind='labels'", a=a["id"])
    cost = sum(
        dec(r["body"].get("actual", 0))
        for r in allrows(c, "select body from docs where aid=:a and kind='costs'", a=a["id"])
    )
    result = quality([(r["body"]["truth"], r["body"]["predicted"]) for r in rows], cost)
    result["missed_critical"] = sum(
        1 for r in rows if r["body"].get("critical") and r["body"]["truth"] and not r["body"]["predicted"]
    )
    return result


def analyse(c, a, item, profile, counter=None):
    if a["mode"] == "PAPER":
        from app.modules.research.paper_models import enqueue

        return enqueue(c, a, "news", item, profile, counter)
    news = doc(c, a, "news", item)
    p = doc(c, a, "models", profile)
    require(
        p and p["state"] == "ACTIVE" and news and news["state"] == "ACTIVE",
        "Aktive Quelle und Modellprofil erforderlich",
    )
    require(news["body"]["license"] in ("CLOUD", "LOCAL"), "Keine Textrechte")
    return {
        "id": job(c, a, "model", dict(id=profile, version=p["version"], news=item, revision=news["version"]))
    }
