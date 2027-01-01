import json
from datetime import timedelta

from app.auth.service import require_fresh
from app.core.db import (
    Problem,
    dec,
    doc,
    docs,
    enc,
    event,
    job,
    now,
    one,
    put,
    require,
    sql,
    uid,
)
from app.core.domain import TEMPLATES, Bot, Group, Params, group_limit
from app.modules.operations.demo import seed
from app.modules.operations.release import build_identity, checks, new_run
from app.modules.research.research import CATEGORIES, TASKS, Profile, Source
from app.modules.trading.book import book, cancel_entries, invalidate, pause, pending, permit, snapshot, state

RESOURCES = ["bots", "risk-groups", "strategies", "sources", "models", "hypotheses"]
OPERATIONS = [
    "safety/pause",
    "safety/cancel-entries",
    "backtests",
    "reconciliations",
    "hypotheses",
    "sources",
]


def permission(c, a, user, path, data):
    parts = path.split("/")
    op = parts[0]
    operator = (
        path in OPERATIONS
        or op == "alerts"
        or (op in ("orders", "jobs") and parts[-1] == "cancel")
        or (op in ("bots", "strategies", "sources") and a["mode"] == "PAPER")
    )
    allowed = user["role"] == "owner" or (user["role"] == "operator" and operator)
    require(allowed, "Berechtigung fehlt", 403)
    # Reading a preview and ordinary research work cannot activate trading.
    routine = (
        op in {"events", "news", "models"}
        or (a["mode"] == "PAPER" and parts[-1] == "analyse" and op in ("hypotheses", "reports", "backtests"))
        or path in {"demo", "paper-sessions", "settings/pilot-preview", "safety/reduce-preview"}
        or (path == "policy" and data.get("preview") is True)
        or (op == "risk-groups" and parts[-1] == "preview")
    )
    if not operator and not routine:
        require_fresh(user)


def validate(c, a, kind, data, i):
    if kind == "bots":
        b = Bot(**data)
        g = doc(c, a, "risk-groups", b.group)
        require(
            g and b.symbol in g["body"]["symbols"] and b.strategy in g["body"]["strategies"],
            "Unzulässige Gruppe, Strategie oder Paar",
        )
        require(a["mode"] == "PAPER" or b.profile != "LAB", "Laborprofil gesperrt")
        return b.model_dump()
    if kind == "risk-groups":
        group = Group(**data)
        require(
            group.weight + sum(dec(r["body"]["weight"]) for r in docs(c, a, kind) if r["id"] != i) <= 1,
            "Gewichte über 100 %",
        )
        return group.model_dump()
    if kind == "sources":
        source = Source(**data)
        if source.official:
            require(c.info.get("role") == "owner", "Offizielle Quellen nur durch Eigentümer", 403)
        require(
            source.category in CATEGORIES and source.url.startswith("https://"),
            "Quelle oder Kategorie ungültig",
        )
        return source.model_dump()
    if kind == "models":
        p = Profile(**data)
        require(p.task in TASKS, "Unbekannte Modellaufgabe")
        return p.model_dump()
    if kind == "strategies":
        require(
            data.get("strategy") in TEMPLATES and data.get("rollback"),
            "Vorlage und Rückkehrplan erforderlich",
        )
        return dict(
            strategy=data["strategy"],
            params=Params(**data.get("params", {})).model_dump(),
            rollback=data["rollback"],
            name=data["name"],
        )
    if kind == "hypotheses":
        require(
            all(data.get(k) for k in ("name", "assumption", "success", "abort", "baseline", "dataset")),
            "Unvollständige Hypothese",
        )
        return data
    raise Problem("Unbekannter Katalog")


def action(c, a, user, path, data, method):
    permission(c, a, user, path, data)
    parts = path.split("/")
    kind = parts[0]
    key = parts[1] if len(parts) > 1 else ""
    sub = parts[2] if len(parts) > 2 else None
    if path in ("paper-cloud/grant", "paper-cloud/revoke"):
        from app.modules.research.paper_cloud import decide

        return decide(c, a, user, key, data)
    if path in ("settings/pilot-preview", "settings/pilot-approve"):
        from app.modules.operations.pilot import approve, stage

        require(a["mode"] == "PAPER", "Zum Einrichten in PAPER wechseln")
        return (stage if path.endswith("preview") else approve)(user, data)
    if kind == "events" and sub == "evaluate":
        from app.modules.research.quality import evaluate

        return evaluate(c, a, key, data, user["name"])
    if sub == "analyse" and kind in ("hypotheses", "backtests", "reports"):
        from app.modules.research.paper_models import enqueue

        require(
            a["mode"] == "PAPER" and set(data) == {"profile"} and isinstance(data["profile"], str),
            "Nur ein PAPER-Modellprofil angeben",
        )
        return enqueue(c, a, kind, key, data["profile"])
    if kind == "news" and sub == "analyse":
        from app.modules.research.quality import analyse

        if a["mode"] == "PAPER":
            require(
                set(data) <= {"profile", "counter"}
                and isinstance(data.get("profile"), str)
                and isinstance(data.get("counter", ""), str),
                "Ungültige Analyseanforderung",
            )
            return analyse(c, a, key, data["profile"], data.get("counter") or None)
        return analyse(c, a, key, data["profile"])
    if path == "fx":
        from app.modules.portfolio.analytics import rate

        return rate(c, a, data)
    if path == "retention":
        from app.modules.portfolio.analytics import cleanup

        return cleanup(c, a, int(data["days"]), data.get("confirm"))
    if path == "proposals":
        from app.modules.research.review import propose

        return propose(c, a, data)
    if path == "demo":
        return {"id": seed(c)["id"]}
    if path == "paper-sessions":
        require(a["mode"] == "PAPER", "PAPER erforderlich")
        a = new_run(c, a, "Neue Simulation")
        amount = dec(data["amount"])
        require(amount >= 0, "Startkapital ungültig")
        if amount:
            book(c, a, uid(), "USDT", amount, "flow", other="external")
        return {"id": a["id"]}
    if path == "deposit":
        require(a["mode"] == "PAPER" and dec(data["amount"]) > 0, "Nur virtuelle Einzahlung")
        return {
            "booked": book(c, a, data["reference"], "USDT", dec(data["amount"]), "flow", other="external")
        }
    if path == "safety/pause":
        pause(c, a, "Manueller Stopp")
    elif path == "safety/resume":
        require(
            data.get("reason")
            and a["sync"]
            and now() - a["sync"] < timedelta(seconds=120)
            and not any(o["state"] in ("SENDING", "UNKNOWN") for o in pending(c, a)),
            "Behebung oder Abgleich fehlt",
            409,
        )
        require(not checks(dict(a, hard=False), now()), "Pilotnachweise fehlen")
        if a["mode"] != "PAPER":
            from app.modules.trading.protection import uncovered

            require(
                uncovered(snapshot(c, a), a["policy"]["bot"], a["policy"]["symbol"]) <= 0,
                "Schutzdeckung fehlt",
            )
        state(c, a, "READY", data["reason"])
        sql(c, "update accounts set enabled=true where current_run")
    elif path == "safety/cancel-entries":
        return {"jobs": cancel_entries(c, a)}
    elif path in ("safety/reduce", "safety/reduce-preview"):
        from app.modules.trading.reduction import reduce_positions

        return reduce_positions(c, a, user, data, path.endswith("-preview"))
    elif path == "discrepancies/cash":
        from app.modules.trading.dispute import request_cash_review

        return request_cash_review(c, a, user, data)
    elif path == "reconciliations":
        return {"id": job(c, a, "sync", {})}
    elif path == "backtests":
        b = doc(c, a, "bots", data["bot"])
        require(b and dec(data["capital"]) > 0, "Bot und Startkapital erforderlich")
        return {
            "id": job(
                c,
                a,
                "replay",
                dict(
                    bot=b,
                    capital=data["capital"],
                    fee=a["policy"]["fee"],
                    seed=0,
                    code=build_identity(),
                    until=now(),
                    zone="UTC",
                ),
            )
        }
    elif kind == "jobs" and sub == "cancel":
        require(
            sql(
                c,
                "update jobs set status='CANCELED' where id=:i and aid=:a and task in ('replay','model','feed') and status in ('PENDING','WORKING')",
                i=key,
                a=a["id"],
            ).rowcount,
            "Abbruch nicht mehr möglich",
            409,
        )
    elif kind == "orders" and sub == "cancel":
        require(
            any(
                o["id"] == key and o["side"] == "BUY" and o["state"] in ("OPEN", "PARTIAL", "RESERVED")
                for o in pending(c, a)
            ),
            "Order nicht stornierbar",
            409,
        )
        return {"jobs": cancel_entries(c, a, key)}
    elif path == "policy":
        require(
            a["mode"] == "PAPER" and data.get("version") == a["version"],
            "Versionskonflikt oder Liveprofil",
            409,
        )
        policy = a["policy"].copy()
        if "public" in data:
            require(isinstance(data["public"], bool), "Marktdaten-Schalter ungültig")
            policy["public"] = data["public"]
        for k in ("cap", "reserve", "loss", "asset", "cluster", "buffer", "drawdown"):
            if k in data:
                require(
                    dec(data[k]) >= 0 and (k not in ("loss", "drawdown") or dec(data[k]) > 0),
                    "Grenzwert ungültig",
                )
                policy[k] = data[k]
        if data.get("preview"):
            return snapshot(c, a, policy)
        invalidate(c, a, "Limitänderung")
        sql(c, "update accounts set policy=:p,version=version+1 where current_run", p=enc(policy))
        event(c, a, "policy.changed", dict(before=a["policy"], after=policy))
    elif kind in RESOURCES or kind in ("alerts", "approvals"):
        if a["mode"] != "PAPER" and kind in ("bots", "risk-groups") and sub != "actions":
            raise Problem("Pilotprofil nur über neue Freigabe ändern", 409)
        old = doc(c, a, kind, key) if key else {}
        require(not key or old, "Eintrag fehlt", 404)
        if kind == "alerts" and sub == "resolve":
            require(data.get("reason"), "Behebung fehlt")
            return put(c, a, kind, key, dict(old["body"], reason=data["reason"]), "RESOLVED", old["version"])
        if kind == "alerts" and sub == "ack":
            return put(c, a, kind, key, old["body"], "ACK", old["version"])
        if kind == "approvals" and sub == "decision":
            proposal = old["body"]
            require(
                old["state"] == "PENDING" and data["version"] == old["version"], "Vorschlag verändert", 409
            )
            if data["approve"]:
                permit(a, now())
                require(
                    proposal["until"] > now().timestamp() and proposal["version"] == a["version"],
                    "Vorschlag abgelaufen",
                )
                for ref, v in proposal["evidence"].items():
                    r = doc(c, a, "events", ref)
                    require(r and r["version"] == v and r["state"] == "CONFIRMED", "Beleg nicht mehr gültig")
                job(c, a, "risk", dict(proposal, review=key), "review" + key)
            return put(
                c, a, kind, key, proposal, "ACCEPTED" if data["approve"] else "REJECTED", old["version"]
            )
        if sub == "test" and kind in ("sources", "models"):
            if kind == "models" and a["mode"] == "PAPER":
                require(old, "Modellprofil fehlt")
                return {"id": job(c, a, "model", dict(id=key, test=True, version=old["version"]))}
            return {"id": job(c, a, "feed" if kind == "sources" else "model", dict(id=key, test=True))}
        if sub == "actions" and kind == "bots":
            op = data["action"]
            if op == "rollback":
                require(
                    a["mode"] == "PAPER" and old["state"] in ("PAUSED", "DRAFT"),
                    "Rückkehr nur im pausierten PAPER-Entwurf",
                    409,
                )
                require(
                    data["version"] == old["version"] and 0 < int(data["prior"]) < old["version"],
                    "Vorgänger oder aktuelle Version ungültig",
                    409,
                )
                require(len(data.get("reason", "").strip()) >= 5, "Rückkehr begründen")
                revision = one(
                    c,
                    "select body->'after' as config from events where kind='bots.changed' and aid=:a and ref=:k and body->>'version'=:v",
                    a=a["id"],
                    k=key,
                    v=str(data["prior"]),
                )
                require(revision, "Vorgängerversion nicht gefunden", 404)
                restored = action(
                    c, a, user, "bots/" + key, dict(revision["config"], version=old["version"]), "PATCH"
                )
                event(
                    c,
                    a,
                    "bot.rollback",
                    dict(
                        prior=data["prior"],
                        before=old["version"],
                        after=restored["version"],
                        reason=data["reason"],
                    ),
                    key,
                )
                return restored
            if op == "clone":
                require(a["mode"] == "PAPER", "Pilot auf eine Instanz begrenzt")
                body = Bot(**dict(old["body"], name=data["name"])).model_dump()
                return put(c, a, kind, uid(), body, "DRAFT")
            allowed = {
                "start": ["DRAFT", "PAUSED", "ERROR", "EXIT_ONLY"],
                "pause": ["RUNNING", "WARMING_UP", "EXIT_ONLY"],
                "exit_only": ["RUNNING", "PAUSED"],
                "archive": ["DRAFT", "PAUSED", "ERROR", "EXIT_ONLY"],
            }
            require(old["state"] in allowed.get(op, []), "Zustandswechsel nicht erlaubt", 409)
            if op == "archive":
                s = snapshot(c, a)
                require(
                    not any(p["owner"] == key and p["asset"] != "USDT" for p in s["positions"])
                    and not any(key in o["plan"]["parts"] for o in s["orders"]),
                    "Bestand oder Order offen",
                    409,
                )
            if op == "start":
                permit(a, now())
                if a["mode"] != "PAPER":
                    require(a["policy"].get("bot") == key, "Keine Pilotfreigabe")
            else:
                invalidate(c, a, "Bot angehalten", key)
            return put(
                c,
                a,
                kind,
                key,
                old["body"],
                dict(start="WARMING_UP", pause="PAUSED", exit_only="EXIT_ONLY", archive="ARCHIVED")[op],
                old["version"],
            )
        version = data.pop("version", None)
        status = data.pop(
            "state",
            old["state"]
            if old
            else "DRAFT"
            if kind in ("bots", "strategies", "models", "sources")
            else "ACTIVE",
        )
        if old:
            require(version == old["version"], f"Versionskonflikt. Aktuell {old['version']}", 409)
            require(old["state"] != "ARCHIVED", "Archiviert")
            if kind == "bots":
                require(
                    old["state"] in ("DRAFT", "PAUSED") and status == old["state"], "Bot zuerst pausieren"
                )
                require(a["mode"] == "PAPER", "Geänderte Pilotregeln benötigen eine neue Pilotfreigabe", 409)
                positions = snapshot(c, a)
                require(
                    not any(key in order["plan"]["parts"] for order in positions["orders"]),
                    "Offener Auftrag muss zuerst abgeglichen werden",
                    409,
                )
                if any(
                    p["owner"] == key and p["asset"] != "USDT" and p["qty"] for p in positions["positions"]
                ):
                    require(
                        all(
                            data.get(field, old["body"][field]) == old["body"][field]
                            for field in ("group", "symbol", "strategy", "profile")
                        ),
                        "Bestehende Position ist an bisherige Strategie, Gruppe und Paar gebunden",
                        409,
                    )
            data = {**old["body"], **data}
        elif kind == "bots":
            require(status == "DRAFT", "Start nur via Aktion")
        require(status in ("ACTIVE", "PAUSED", "DRAFT", "ARCHIVED"), "Ungültiger Status")
        if kind == "hypotheses":
            from app.modules.research.lab import freeze

            obj = freeze(c, a, data, user["name"])
        else:
            obj = validate(c, a, kind, data, key)
        if old and kind == "bots":
            proposed = json.loads(enc(obj))
            comparison = {
                field: [old["body"].get(field), value]
                for field, value in proposed.items()
                if old["body"].get(field) != value
            }
            if set(comparison) - {"name", "revision"} and obj["revision"] == old["body"]["revision"]:
                obj["revision"] = "v" + str(version + 1)
            event(
                c,
                a,
                "bot.configuration.checked",
                dict(
                    previous=version,
                    version=version + 1,
                    changes=comparison,
                    validation="Schema, Gruppe, Bestand und offene Aufträge geprüft",
                    rollback=version,
                ),
                key,
            )
        if kind == "strategies":
            obj["previous"] = version
            obj["changes"] = {
                field: [old["body"].get(field), value]
                for field, value in json.loads(enc(obj)).items()
                if old
                and field in ("params", "strategy", "name", "rollback")
                and value != old["body"].get(field)
            }
            obj["validation"] = "Parameterschema gültig"
        if kind == "models" and status == "ACTIVE":
            require(
                old
                and any(
                    r["body"].get("test")
                    and (a["mode"] != "PAPER" or r["body"].get("contract") == "paper-v1")
                    and r["body"]["profile"]["id"] == key
                    and r["body"]["profile"]["body"] == json.loads(enc(obj))
                    for r in docs(c, a, "model-runs")
                ),
                "Zuerst dieses Modellprofil erfolgreich testen",
                409,
            )
        if sub == "preview":
            s = snapshot(c, a)
            bound = sum(
                s["values"].get(b["id"], 0)
                + sum(o["reserved"] for o in s["orders"] if b["id"] in o["plan"]["parts"])
                for b in docs(c, a, "bots")
                if b["body"]["group"] == key
            )
            limit = group_limit(s["budget"], Group(**obj))
            blocked = [
                b["body"]["name"]
                for b in docs(c, a, "bots")
                if b["body"]["group"] == key
                and (
                    bound >= limit
                    or status != "ACTIVE"
                    or b["body"]["symbol"] not in obj["symbols"]
                    or b["body"]["strategy"] not in obj["strategies"]
                )
            ]
            return dict(limit=limit, bound=bound, over=max(0, bound - limit), blocked=blocked)
        if old and kind in ("risk-groups", "bots"):
            invalidate(c, a, "Konfiguration geändert")
            sql(c, "update accounts set version=version+1 where current_run")
        return put(c, a, kind, key or uid(), obj, status, version)
    else:
        raise Problem("Aktion nicht verfügbar", 404)
    return dict(state=a["state"], reason=a["reason"])
