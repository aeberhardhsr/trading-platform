"""Owner decisions for a single PAPER projection. No trading approval is created here."""

import re
from datetime import datetime, timedelta
from typing import Literal

from pydantic import Field, ValidationError

from app.auth.service import require_fresh
from app.core.db import Problem, allrows, digest, doc, enc, now, one, put, require, sql
from app.core.domain import Strict
from app.modules.research import paper_budget, paper_models
from app.modules.research.research import model_request

PREFIX = "paper-cloud-"
CONTRACT = "paper-cloud-v1"
LIFETIME = timedelta(hours=24)
KINDS = ("hypotheses", "backtests", "reports")


class Grant(Strict):
    kind: Literal["hypotheses", "backtests", "reports"]
    key: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    profile: str = Field(pattern=r"^[A-Za-z0-9_-]{1,128}$")
    task: Literal["Hypothesen", "Testauswertung", "Bericht"]
    provider: Literal["OpenAI"]
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    version: int = Field(strict=True, ge=0)
    data_class: Literal["CLOUD"]
    source_rights: Literal["OWNED"]
    rights_ref: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,63}$")


class Revoke(Strict):
    id: str = Field(pattern=r"^paper-cloud-[a-f0-9]{64}$")
    version: int = Field(strict=True, gt=0)


def owner(a, user):
    require(a["mode"] == "PAPER" and user["role"] == "owner", "Nur für PAPER-Eigentümer", 403)


def check_origin(kind, body):
    """Only attestable own projections. External rights cannot be inferred from an aggregate."""
    require(kind in KINDS and isinstance(body, dict), "Unbekannte Datenherkunft")
    permitted = {
        "hypotheses": {
            "name",
            "assumption",
            "success",
            "abort",
            "baseline",
            "dataset",
            "bot",
            "variants",
            "max_runs",
            "capital",
            "seconds",
            "max_cost",
            "scheduled",
            "predecessor",
            "periods",
            "final_test",
            "execution",
            "author",
            "instance",
            "fee",
            "code",
            "zone",
            "seed",
        },
        "backtests": {"inputs", "bars", "events", "variants", "holdout"},
        "reports": {"day", "net", "economic", "cost", "rejected", "totals", "risks", "differences"},
    }
    require(
        set(body) <= permitted[kind] | {"data_class", "license", "source_rights"},
        "Unbekanntes Eingabeformat bleibt lokal",
    )
    if kind == "backtests":
        require(
            body.get("events") == []
            and all(v.get("retrospective") is False for v in body["variants"] if v["status"] == "DONE"),
            "Test mit Ereignisbezug oder unklarer Herkunft bleibt lokal",
        )

    def inspect(value):
        if isinstance(value, list):
            for v in value:
                inspect(v)
        if isinstance(value, dict):
            for k, v in value.items():
                if k in ("license", "data_class"):
                    require(v == "CLOUD", "Datenklasse für Cloud gesperrt")
                if k == "source_rights":
                    require(v == "OWNED", "Quellenrechte ungeklärt")
                require(
                    k
                    not in (
                        "news",
                        "source",
                        "sources",
                        "source_id",
                        "source_ids",
                        "evidence",
                        "counter",
                        "source_refs",
                        "articles",
                        "external",
                        "url",
                        "provenance",
                    ),
                    "Fremdbezug nicht freigabefähig",
                )
                inspect(v)

    inspect(body)


def binding(a, row, p, item):
    require(
        a["mode"] == "PAPER"
        and p.provider == "OpenAI"
        and p.cloud
        and row
        and type(row["version"]) is int
        and row["version"] > 0,
        "Unzulässiges Cloudprofil",
    )
    paper_budget.estimate(p)
    ref = item["refs"][0]
    require(ref["kind"] in KINDS and len(item["refs"]) == 1, "Unbekannte Projektion")
    scope = dict(kind=ref["kind"], key=ref["id"], task=p.task, provider=p.provider, profile=row["id"])
    identifier = PREFIX + digest([a["id"], scope])
    messages, _, schema = model_request(p, item)
    stamp = dict(
        **scope,
        contract=CONTRACT,
        account=a["id"],
        input_version=ref["version"],
        profile_version=row["version"],
        model=p.model,
        projection=digest(item["inputs"]),
        fingerprint=digest([CONTRACT, a["id"], scope, ref, row["version"], p.model_dump(), messages, schema]),
    )
    return identifier, stamp, messages


def candidate(c, a, kind, key, profile):
    require(kind in KINDS and profile, "Unbekannte Projektion")
    row = doc(c, a, "models", profile)
    p = paper_models.check_profile(row)
    require(p.provider == "OpenAI", "Nur für OpenAI")
    item = paper_models.project(c, a, p, kind, key)
    return binding(a, row, p, item)


def preview(c, a, user, kind, key, profile):
    owner(a, user)
    identifier, stamp, messages = candidate(c, a, kind, key, profile)
    current = doc(c, a, "releases", identifier)
    return dict(
        id=identifier,
        scope=stamp,
        messages=messages,
        version=current["version"] if current else 0,
        state=effective_state(current, stamp),
    )


def effective_state(current, stamp):
    if current is None:
        return "BLOCKED"
    if current["state"] == "CLOUD_REVOKED":
        return "CLOUD_REVOKED"
    try:
        check_decision(current, stamp)
    except Problem:
        return "BLOCKED"
    return "CLOUD_GRANTED"


def outstanding(c, a, user):
    owner(a, user)
    return allrows(
        c,
        """select id,version,body from docs where aid=:aid and kind='releases'
                   and id like 'paper-cloud-%' and state='CLOUD_GRANTED'
                   and body->>'contract'=:contract order by created desc""",
        aid=a["id"],
        contract=CONTRACT,
    )


def decide(c, a, user, op, data):
    owner(a, user)
    require_fresh(user)
    require(op in ("grant", "revoke"), "Unbekannte Freigabeaktion")
    try:
        request = Grant(**data) if op == "grant" else Revoke(**data)
    except ValidationError:
        raise Problem("Ungültige Freigabe oder fehlender Rechtebeleg") from None
    if isinstance(request, Grant):
        require(
            not request.rights_ref.lower().startswith(("sk-", "ghp_", "github_pat_")),
            "Nur eine interne Belegkennung angeben",
        )
        identifier, _, _ = candidate(c, a, request.kind, request.key, request.profile)
    else:
        identifier = request.id
    # Also serialize first inserts, for which no row lock exists yet.
    sql(c, "select pg_advisory_xact_lock(740512,hashtext(:id))", id=identifier)
    old = doc(c, a, "releases", identifier)
    require(request.version == (old["version"] if old else 0), "Freigabeversion geändert", 409)
    if old:
        require(
            old["body"].get("contract") == CONTRACT and old["body"].get("account") == a["id"],
            "Fremder Freigabezweck",
        )
    if isinstance(request, Grant):
        lock_inputs(c, a, request.kind, request.key, request.profile)
        current, stamp, _ = candidate(c, a, request.kind, request.key, request.profile)
        require(
            current == identifier
            and stamp["fingerprint"] == request.fingerprint
            and stamp["task"] == request.task
            and stamp["provider"] == request.provider,
            "Projektion geändert. Vorschau erneut prüfen",
            409,
        )
        at = now()
        body = dict(
            **stamp,
            actor=user["name"],
            granted_at=at,
            expires=at + LIFETIME,
            data_class=request.data_class,
            source_rights=request.source_rights,
            rights_ref=request.rights_ref,
        )
        state = "CLOUD_GRANTED"
    else:
        require(old and old["state"] == "CLOUD_GRANTED", "Keine widerrufbare Freigabe", 409)
        body = dict(old["body"], revoked_by=user["name"], revoked_at=now())
        state = "CLOUD_REVOKED"
    saved = put(c, a, "releases", identifier, body, state, request.version or None)
    return dict(id=identifier, version=saved["version"], state=state)


def lock_inputs(c, a, kind, key, profile):
    lock_documents(c, a, [("models", profile), (kind, key)])


def lock_documents(c, a, keys):
    # Do not change doc() globally. The gateway holds only the dependencies of this attempt.
    for k, i in sorted(set(keys)):
        require(
            one(
                c, "select id from docs where aid=:aid and kind=:k and id=:i for share", aid=a["id"], k=k, i=i
            ),
            "Eingabe fehlt",
        )


def check_decision(release, stamp):
    require(
        release
        and release["state"] == "CLOUD_GRANTED"
        and type(release["version"]) is int
        and release["version"] > 0,
        "OpenAI-Freigabe fehlt oder wurde widerrufen",
        403,
    )
    body = release["body"]
    require(
        isinstance(body, dict)
        and set(body)
        == set(stamp) | {"actor", "granted_at", "expires", "data_class", "source_rights", "rights_ref"}
        and enc({k: body[k] for k in stamp}) == enc(stamp)
        and body["data_class"] == "CLOUD"
        and body["source_rights"] == "OWNED"
        and isinstance(body["rights_ref"], str)
        and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{2,63}", body["rights_ref"])
        and isinstance(body["actor"], str)
        and body["actor"].strip(),
        "Freigabe oder Quellenrechte nicht mehr gültig",
        403,
    )
    try:
        start = datetime.fromisoformat(body["granted_at"])
        end = datetime.fromisoformat(body["expires"])
        require(start <= now() < end and end - start == LIFETIME, "Freigabe abgelaufen", 403)
    except (ValueError, TypeError, OverflowError):
        raise Problem("Freigabezeit ungültig", 403) from None


def authorize(c, a, row, p, item):
    identifier, stamp, _ = binding(a, row, p, item)
    release = doc(c, a, "releases", identifier)
    check_decision(release, stamp)
    item["refs"][0]["grant"] = dict(
        id=identifier, version=release["version"], fingerprint=stamp["fingerprint"]
    )
    item["license"] = "CLOUD"


def locked_dispatch(c, a, data, item):
    # The caller holds this independent transaction through the HTTP operation. Revocation
    # either commits before this check or waits for the already admitted request.
    keys = [("models", data["id"])]
    for ref in item["refs"]:
        keys.append((ref["kind"], ref["id"]))
        if ref["kind"] == "news":
            keys.append(("sources", ref["source"]))
        elif "grant" in ref:
            keys.append(("releases", ref["grant"]["id"]))
    lock_documents(c, a, keys)
    require(
        one(
            c,
            """select id from accounts where id=:aid and current_run and enabled and mode='PAPER'
                 and current_database()='paper' and current_setting('transaction_isolation')='read committed'""",
            aid=a["id"],
        ),
        "PAPER-Sitzung inaktiv",
    )
    return paper_models.restore(c, a, doc(c, a, "models", data["id"]), data)
