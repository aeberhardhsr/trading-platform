"""PAPER-only input projections. The queue carries identities, never caller-supplied text."""

import re
from datetime import date, datetime, timedelta
from email.utils import parsedate_to_datetime
from typing import Annotated, Literal

from pydantic import Field, ValidationError

from app.core.db import Problem, dec, digest, doc, enc, job, now, require
from app.core.domain import Strict
from app.modules.research.research import CATEGORIES, Profile, model_request

Text = Annotated[str, Field(min_length=1, max_length=3000)]


class Cited(Strict):
    sources: list[Text] = Field(min_length=1, max_length=2)


class Classification(Cited):
    summary: Text
    direction: Literal["UP", "DOWN", "UNKNOWN"]
    confidence: float = Field(ge=0, le=1)


class Translation(Cited):
    translation: Text
    target: Literal["de"]


class Entities(Cited):
    entities: list[Annotated[str, Field(min_length=1, max_length=120)]] = Field(max_length=100)


class Comparison(Cited):
    verdict: Literal["CONSISTENT", "CONTRADICTORY", "UNCLEAR"]
    rationale: Text


class Hypothesis(Cited):
    hypothesis: Text
    falsification: Text


class Evaluation(Cited):
    findings: Text
    limitations: Text


class Report(Cited):
    summary: Text
    caveats: Text


# Input type, permitted state, response schema and system instruction.
TASKS: dict[str, tuple[str, str, type[Cited], str]] = {
    "Klassifikation": ("news", "ACTIVE", Classification, "Klassifiziere die Meldung und ihre Richtung."),
    "Übersetzung": ("news", "ACTIVE", Translation, "Übersetze die Meldung ins Deutsche."),
    "Entitäten": ("news", "ACTIVE", Entities, "Extrahiere nur ausdrücklich genannte Entitäten."),
    "Gegenprüfung": ("news", "ACTIVE", Comparison, "Vergleiche die zwei Belege auf Widersprüche."),
    "Hypothesen": (
        "hypotheses",
        "ACTIVE",
        Hypothesis,
        "Formuliere eine prüfbare alternative Hypothese mit Widerlegungskriterium.",
    ),
    "Testauswertung": (
        "backtests",
        "DONE",
        Evaluation,
        "Vergleiche Ergebnis und Basislinie. Beachte Rückschau und fehlgeschlagene Varianten.",
    ),
    "Bericht": (
        "reports",
        "CLOSED",
        Report,
        "Erläutere den abgeschlossenen PAPER-Tag. Kennzeichne fehlende Werte.",
    ),
}


def check_profile(row, test=False):
    require(
        row and (row["state"] == "ACTIVE" or test and row["state"] in ("DRAFT", "PAUSED")),
        "Modellprofil nicht verfügbar",
    )
    try:
        p = Profile(**row["body"])
    except (TypeError, ValidationError):
        raise Problem("Ungültiges Modellprofil") from None
    require(p.task in TASKS, "Unbekannte Modellaufgabe")
    if p.provider == "OpenAI":
        require(
            row["body"].get("cloud") is True and p.price and p.price > 0, "Preis oder Cloudfreigabe fehlt"
        )
    else:
        require(not re.search(r"cloud|://", p.model, re.I), "Nur lokale Ollama-Modelle erlaubt")
    return p


def plain(value):
    require(isinstance(value, str) and value.strip(), "Eingabetext fehlt")
    return value.strip()


def news_data(c, a, row, p):
    b = row["body"]
    source = doc(c, a, "sources", b["source"])
    require(
        source and source["state"] == "ACTIVE" and type(source["version"]) is int and source["version"] > 0,
        "Quelle nicht aktiv",
    )
    rights = (b.get("license"), source["body"].get("license"))
    require(all(x in ("LOCAL", "CLOUD") for x in rights), "Keine Textrechte")
    if p.provider == "OpenAI":
        require(rights == ("CLOUD", "CLOUD") and p.cloud, "Keine Cloudrechte")
    try:
        stamp = datetime.fromisoformat(b["published"])
    except ValueError:
        stamp = parsedate_to_datetime(b["published"])
    current = now()
    require(stamp.tzinfo and stamp <= current < stamp + timedelta(hours=24), "Meldung veraltet")
    text = plain(b["text"])
    payload = dict(text=text)
    if p.task == "Übersetzung":
        payload.update(target="de")
    elif p.task == "Klassifikation":
        require(b["category"] in CATEGORIES, "Unbekannte Kategorie")
        payload.update(category=b["category"])
    elif p.task == "Entitäten":
        payload.update(scope="Personen, Organisationen, Assets und Orte")
    return payload, source


def internal_data(kind, row):
    b = row["body"]
    if kind == "hypotheses":
        return {k: plain(b[k]) for k in ("assumption", "baseline", "dataset", "success", "abort")}
    if kind == "reports":
        day = date.fromisoformat(b["day"])
        require(day.isoformat() == row["id"] and day < now().date(), "Berichtsdatum ungültig")
        require(
            type(b["rejected"]) is int and b["rejected"] >= 0 and dec(b["cost"]) >= 0, "Bericht unvollständig"
        )
        return dict(
            day=b["day"],
            rejected=b["rejected"],
            **{k: str(dec(b[k])) if b[k] is not None else None for k in ("net", "economic", "cost")},
        )
    require(
        kind == "backtests" and isinstance(b["variants"], list) and 1 <= len(b["variants"]) <= 50,
        "Testergebnis fehlt",
    )
    results = []
    for i, v in enumerate(b["variants"]):
        require(
            type(v["index"]) is int and v["index"] == i and v["status"] in ("DONE", "FAILED", "LIMIT"),
            "Variante ungültig",
        )
        entry = dict(index=i, status=v["status"])
        if v["status"] == "DONE":
            require(
                type(v["retrospective"]) is bool and 0 <= dec(v["result"]["drawdown"]) <= 1,
                "Rückschauangabe fehlt",
            )
            entry.update(
                net=str(dec(v["result"]["net"])),
                baseline=str(dec(v["baseline"]["net"])),
                drawdown=str(dec(v["result"]["drawdown"])),
                retrospective=v["retrospective"],
            )
        results.append(entry)
    require(any(v["status"] == "DONE" for v in results), "Kein abgeschlossener Test")
    require(
        b["holdout"]
        in ("OHNE_ABSCHLUSSTEST", "BEREITS_VERWENDET", "ERSTMALIG_AUSGEWERTET", "ZURÜCKGEHALTEN"),
        "Prüfzeitraum unklar",
    )
    return dict(variants=results, holdout=b["holdout"])


def project(c, a, p, kind, key, counter=None):
    expected, state, _, _ = TASKS[p.task]
    require(a["mode"] == "PAPER" and kind == expected, "Unpassende Daten für Modellaufgabe")
    require((p.task == "Gegenprüfung") == bool(counter), "Zweiter Beleg nur für Gegenprüfung erforderlich")
    refs = []
    inputs = []
    for identifier in [key, counter] if counter else [key]:
        require(
            isinstance(identifier, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", identifier),
            "Ungültige Referenz",
        )
        r = doc(c, a, kind, identifier)
        require(
            r and type(r["version"]) is int and r["version"] > 0 and r["state"] == state,
            "Eingabe fehlt oder Status geändert",
        )
        ref = dict(kind=kind, id=identifier, version=r["version"])
        try:
            if kind == "news":
                data, source = news_data(c, a, r, p)
                ref.update(
                    source=source["id"],
                    source_version=source["version"],
                    document=digest(r["body"]),
                    source_digest=digest(source["body"]),
                )
            else:
                data = internal_data(kind, r)
                if p.provider == "OpenAI":
                    from app.modules.research.paper_cloud import check_origin

                    check_origin(kind, r["body"])
                    ref["document"] = digest(r["body"])
        except (KeyError, TypeError, ValueError, OverflowError):
            raise Problem("Eingabedaten unvollständig") from None
        refs.append(ref)
        inputs.append(dict(reference=f"{kind}/{identifier}.{r['version']}", data=data))
    if counter:
        require(
            refs[0]["source"] != refs[1]["source"]
            and len({" ".join(x["data"]["text"].casefold().split()) for x in inputs}) == 2,
            "Zwei unterschiedliche Meldungen und Quellen erforderlich",
        )
    return dict(
        id=inputs[0]["reference"],
        inputs=inputs,
        refs=refs,
        license="CLOUD" if kind == "news" and p.provider == "OpenAI" else "LOCAL",
    )


def prepare(c, a, p, kind, key, counter=None, *, profile_row=None):
    item = project(c, a, p, kind, key, counter)
    if kind != "news" and p.provider == "OpenAI":
        from app.modules.research.paper_cloud import authorize

        authorize(c, a, profile_row, p, item)
    return item


def enqueue(c, a, kind, key, profile, counter=None):
    require(a["mode"] == "PAPER", "Nur für PAPER")
    row = doc(c, a, "models", profile)
    p = check_profile(row)
    item = prepare(c, a, p, kind, key, counter, profile_row=row)
    model_request(p, item)
    body = dict(id=profile, version=row["version"], task=p.task, refs=item["refs"])
    return {"id": job(c, a, "model", body)}


def restore(c, a, row, data):
    require(a["mode"] == "PAPER" and row and row["id"] == data.get("id"), "Modellprofil fehlt")
    test = data.get("test") is True
    p = check_profile(row, test)
    if test:
        require(
            set(data) in ({"id", "test"}, {"id", "test", "version"})
            and data.get("version", row["version"]) == row["version"],
            "Testprofil geändert",
        )
        examples = {
            "Hypothesen": dict(
                assumption="A übertrifft B",
                success="positiv",
                abort="negativ",
                baseline="B",
                dataset="synthetisch",
            ),
            "Testauswertung": dict(
                variants=[
                    dict(index=0, status="DONE", net="2", baseline="1", drawdown="0.1", retrospective=True)
                ],
                holdout="OHNE_ABSCHLUSSTEST",
            ),
            "Bericht": dict(day="2000-01-01", net="2", economic="1", cost="1", rejected=0),
        }
        inputs = [
            dict(reference="synthetic", data=examples.get(p.task, {"text": "Synthetic Bitcoin example"}))
        ]
        if p.task == "Gegenprüfung":
            inputs.append(dict(reference="synthetic-2", data={"text": "Zweiter synthetischer Beleg"}))
        return p, dict(id="synthetic", license="CLOUD", inputs=inputs, refs=[])
    refs = data.get("refs")
    require(
        set(data) == {"id", "version", "task", "refs"}
        and data["task"] == p.task
        and type(data["version"]) is int
        and data["version"] == row["version"]
        and isinstance(refs, list)
        and len(refs) == (2 if p.task == "Gegenprüfung" else 1)
        and all(isinstance(r, dict) and type(r.get("version")) is int for r in refs),
        "Ungültiger oder veralteter Modellauftrag",
    )
    item = prepare(
        c,
        a,
        p,
        refs[0].get("kind"),
        refs[0].get("id"),
        refs[1].get("id") if len(refs) > 1 else None,
        profile_row=row,
    )
    require(
        all(type(r.get("source_version")) is int for r in refs if r.get("kind") == "news")
        and enc(refs) == enc(item["refs"]),
        "Eingabe oder Quellenfreigabe geändert",
    )
    return p, item
