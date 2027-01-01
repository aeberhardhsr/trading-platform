"""Admission accounting for PAPER model jobs. No provider billing integration."""

import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from decimal import localcontext

from app.core.db import Problem, allrows, dec, doc, enc, event, one, put, require, sql

CAP = D("15")
# Local policy inherited from the PAPER draft, not a provider price lookup.
PRICE_FLOOR = D("0.0000005")


def estimate(p):
    from app.modules.research.research import TASKS

    require(p.task in TASKS, "Unbekannte Modellaufgabe")
    price = dec(p.price) if p.price is not None else D(0)
    require(price >= 0, "Negativer Modellpreis")
    if p.provider == "OpenAI":
        require(
            p.cloud and p.model == "gpt-6-luna" and price >= PRICE_FLOOR,
            "PAPER-Preismodell oder Cloudfreigabe fehlt",
        )
        units = 4 * p.context + 8192 + p.output
    else:
        require(p.provider == "Ollama", "Unbekannter Anbieter")
        units = p.context + p.output
    # dec() allows up to 64 fractional digits. Never round a small excess down to the cap.
    with localcontext() as ctx:
        ctx.prec = 100
        amount = price * units
        require(amount <= CAP, "PAPER-Gesamtbudget erschöpft")
        return amount


def charge(row):
    b = row["body"]
    require(
        isinstance(b, dict)
        and row["state"] in ("RESERVED", "DONE")
        and b.get("provider") in ("OpenAI", "Ollama")
        and isinstance(b.get("task"), str)
        and b["task"].strip()
        and b.get("estimate") is not None
        and (row["state"] != "DONE" or "actual" in b),
        "Kostenstand unvollständig",
    )
    reserved = dec(b["estimate"])
    actual = dec(b.get("actual", reserved))
    require(reserved >= 0 and actual >= 0, "Negativer Kostenstand")
    return max(reserved, actual)


def lock_budget(c):
    # A separate statement after the lock is essential for a fresh READ COMMITTED snapshot.
    sql(c, "select pg_advisory_xact_lock(740501)")


def database_time(c):
    clock = one(
        c,
        """select clock_timestamp() as stamp, current_database() as db,
                current_setting('transaction_isolation') as isolation""",
    )
    require(clock["db"] == "paper" and clock["isolation"] == "read committed", "PAPER-Budgetkontext ungültig")
    return clock["stamp"].astimezone(timezone.utc)


def charged_until(row, current):
    """An unresolved attempt occupies every subsequent window, even after a crash."""
    created = row["created"]
    require(created is not None and created <= current, "Ungültige Kostenzeit")
    if row["state"] == "RESERVED":
        return current
    if "settled_at" in row["body"]:
        try:
            end = datetime.fromisoformat(row["body"]["settled_at"])
        except (ValueError, TypeError, OverflowError):
            raise Problem("Ungültige Abschlusszeit") from None
        require(end.tzinfo and created <= end <= current, "Ungültige Abschlusszeit")
        return end
    # Legacy direct DONE inserts completed on creation. Updated legacy documents used
    # transaction time for created, so prefer the audit timestamp or keep counting them.
    if row["version"] == 1:
        return created
    end = row["legacy_end"]
    if not end:
        return current
    end = datetime.fromisoformat(end)
    require(end.tzinfo and created <= end <= current, "Ungültige Kostenzeit")
    return end


def reserve(c, a, p, key):
    require(a["mode"] == "PAPER", "Nur für PAPER")
    amount = estimate(p)
    lock_budget(c)
    current = database_time(c)
    start = current.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    day = current.replace(hour=0, minute=0, second=0, microsecond=0)
    # Include prior sessions and every provider. Broken/future timestamps cannot hide spend.
    rows = allrows(
        c,
        """select cast(d.body as text) as raw_cost, d.state, d.created, d.version,
             case when d.state='DONE' and d.version>1 and not (d.body ? 'settled_at')
                  then (select cast(max(e.created) as text) from events e
                        where e.aid=d.aid and e.ref=d.id and e.kind='costs.changed'
                          and e.body->>'state'='DONE' and e.body->>'version'=cast(d.version as text))
             end as legacy_end
           from docs d where d.kind='costs'""",
    )
    with localcontext() as ctx:
        ctx.prec = 100
        total = provider_day = provider_month = task_day = task_month = D(0)
        for r in rows:
            # Preserve exact amounts even for legacy JSON numbers rather than decimal strings.
            require(r["raw_cost"] is not None, "Kostenstand unvollständig")
            r["body"] = json.loads(r["raw_cost"], parse_float=D)
            value = charge(r)
            through = charged_until(r, current)
            if through < start:
                continue
            total += value
            if r["body"]["provider"] == p.provider:
                provider_month += value
                today = through >= day
                if today:
                    provider_day += value
                if r["body"]["task"] == p.task:
                    task_month += value
                    if today:
                        task_day += value
        require(total + amount <= CAP, "PAPER-Gesamtbudget erschöpft")
        for used, limit, task_used, task_limit in (
            (provider_day, p.daily, task_day, p.task_daily),
            (provider_month, p.monthly, task_month, p.task_monthly),
        ):
            require(used + amount <= limit, "Modellbudget erschöpft")
            require(
                task_used + amount <= (limit if task_limit is None else task_limit),
                "Aufgabenbudget erschöpft",
            )
    require(not doc(c, a, "costs", key), "Reservierung bereits vorhanden")
    cost = put(c, a, "costs", key, dict(task=p.task, provider=p.provider, estimate=amount), "RESERVED")
    require(day <= cost["created"] < day + timedelta(days=1), "Budgetzeitraum geändert")
    return cost


def before_send(c, a, cost, p):
    """Called after input locks, endpoint setup and any waiting, directly before POST."""
    current = one(
        c,
        """select created, version, body, state from docs
                   where aid=:aid and kind='costs' and id=:id for share nowait""",
        aid=a["id"],
        id=cost["id"],
    )
    require(
        a["mode"] == "PAPER"
        and current
        and current["state"] == "RESERVED"
        and current["version"] == cost["version"]
        and current["created"] == cost["created"]
        and current["body"] == cost["body"]
        and current["body"]["provider"] == p.provider
        and current["body"]["task"] == p.task
        and charge(current) >= estimate(p),
        "Reservierung vor Versand ungültig",
    )
    stamp = database_time(c)
    require(
        stamp.replace(hour=0, minute=0, second=0, microsecond=0) <= current["created"] <= stamp,
        "Budgetzeitraum vor Versand geändert",
    )


def settle(c, a, cost, tokens, p):
    # put() normally replaces created with the worker's transaction start (possibly last month).
    # Preserve the original reservation instant and the document change audit instead.
    require(a["mode"] == "PAPER" and type(tokens) is int and tokens > 0, "Ungültiger Tokenverbrauch")
    # Acquire the cost row before sampling the completion time: waiting on a writer
    # or on the global budget lock must not backdate a cross-period settlement.
    lock_budget(c)
    require(
        one(
            c,
            """select id from docs where aid=:aid and kind='costs'
                     and id=:id and state='RESERVED' for update""",
            aid=a["id"],
            id=cost["id"],
        ),
        "Ungültige Reservierung",
    )
    stamp = database_time(c)
    require(
        cost["created"] <= stamp
        and cost["state"] == "RESERVED"
        and cost["body"]["provider"] == p.provider
        and cost["body"]["task"] == p.task,
        "Ungültige Reservierung",
    )
    with localcontext() as ctx:
        ctx.prec = 100
        actual = max(dec(tokens) * (p.price or 0), dec(cost["body"].get("actual", 0)))
        body = dict(cost["body"], actual=actual, settled_at=stamp.isoformat())
    updated = one(
        c,
        """update docs set body=:body,state='DONE',version=version+1
                  where aid=:aid and kind='costs' and id=:key and state='RESERVED' and version=:version
                    and created=:created and body=cast(:original as jsonb)
                  returning version""",
        created=cost["created"],
        original=enc(cost["body"]),
        body=enc(body),
        aid=a["id"],
        key=cost["id"],
        version=cost["version"],
    )
    require(updated, "Ungültige Reservierung")
    event(
        c,
        a,
        "costs.changed",
        dict(before=cost, after=body, state="DONE", version=updated["version"]),
        cost["id"],
    )
    return body["actual"]
