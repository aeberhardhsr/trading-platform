"""Cooperative process fencing. No schema, credentials or persistent release flags."""

import os
from base64 import urlsafe_b64encode
from functools import cache
from hashlib import sha256

from app.core.config import APP_DIR
from app.core.db import MODES, one, require

PARTITIONED = ("gateway", "news", "scheduler")
TASKS = ("model", "check-gateway", "feed", "article", "check-news")
SCOPES = {"paper": ("PAPER",), "external": ("LIVE", "TESTNET")}
# Two-key session locks are local to a database. Key 0 owns the admission
# decision, key 1 serializes handover against every in-flight transaction.
NAMESPACE = 740521
LANES = {"gateway": 2, "check-gateway": 3, "news": 4, "check-news": 5, "scheduler": 6}


def modes(role):
    scope = os.getenv("WORKER_SCOPE")
    if role in PARTITIONED:
        require(scope in SCOPES, "Betriebsbereich fehlt oder ist ungültig", 503)
        return SCOPES[scope]
    require(scope is None, "Unerwarteter Betriebsbereich", 503)
    return MODES


@cache
def release_key():
    from app.modules.operations.release import build_identity

    checksum = sha256(build_identity().encode())
    for folder in ("templates", "static"):
        for path in sorted((APP_DIR / folder).rglob("*")):
            if path.is_file():
                checksum.update(path.relative_to(APP_DIR).as_posix().encode() + b"\0")
                checksum.update(sha256(path.read_bytes()).digest())
    return checksum.hexdigest()


def label():
    # Short enough for PostgreSQL's application_name without truncation.
    return "paper-" + urlsafe_b64encode(bytes.fromhex(release_key())).decode()


def take_lane(c, mode, lane):
    row = one(
        c,
        """select current_database() as db, pg_backend_pid() as pid,
                      pg_try_advisory_lock(:ns,:lane) as acquired""",
        ns=NAMESPACE,
        lane=LANES[lane],
    )
    require(row["db"] == mode.lower() and row["acquired"], "Worker bereits belegt oder falsche DB", 503)
    return (mode, lane, row["pid"])


def check_lane(c, owner):
    mode, lane, pid = owner
    require(
        one(
            c,
            """select 1 from pg_locks where locktype='advisory' and granted
          and mode='ExclusiveLock' and classid=:ns and objid=:lane and objsubid=2
          and pid=pg_backend_pid() and pid=:pid and current_database()=:db""",
            ns=NAMESPACE,
            lane=LANES[lane],
            pid=pid,
            db=mode.lower(),
        ),
        "Worker-Sperre verloren",
        503,
    )


def inventory(c):
    return one(
        c,
        """select
        (select count(*) from jobs where task=any(:tasks)
         and (status is null or status not in ('DONE','FAILED','CANCELED'))) as outstanding,
        (select count(*) from docs where kind='costs' and state is distinct from 'DONE') as unresolved""",
        tasks=list(TASKS),
    )


def legacy_reservations(c):
    # This exception is limited to the reviewed cohort of failed attempts.
    # It never writes to jobs or costs and does not affect the budget calculation.
    return one(
        c,
        r"""select count(*) as n,
    coalesce(bool_and(coalesce(
        d.state='RESERVED' and d.version=1 and d.created<=clock_timestamp()
        and d.body->>'provider'='OpenAI' and d.body->>'task'='Klassifikation'
        and not (d.body ? 'actual') and (d.body->>'estimate')::numeric=0.003072
        and j.task='model' and j.status='FAILED'
        and substring(d.id from '-([1-9][0-9]*)$')::integer between 1 and j.attempts,
        false)),false) as eligible,
    encode(sha256(convert_to(string_agg(jsonb_build_array(
        d.aid,d.id,d.version,d.state,extract(epoch from d.created),d.body,
        j.id,j.status,j.attempts,extract(epoch from j.created))::text,
        E'\n' order by d.aid collate "C",d.id collate "C"),'UTF8')),'hex') as fingerprint
    from docs d left join jobs j on j.aid=d.aid and j.id=regexp_replace(d.id,'-[0-9]+$','')
    where d.kind='costs' and d.state is distinct from 'DONE'""",
    )


def require_drained(c):
    counts = inventory(c)
    require(not counts["outstanding"], "Offene PAPER-Aufträge", 503)
    expected = os.getenv("PAPER_CARRYOVER", "")
    if counts["unresolved"] or expected:
        require(expected and counts["unresolved"] == 13, "Offene PAPER-Kosten", 503)
        old = legacy_reservations(c)
        require(
            old["eligible"] and old["n"] == 13 and old["fingerprint"] == expected,
            "Offene PAPER-Kosten weichen von der Übernahme ab",
            503,
        )


def schema_ready(c):
    return (
        one(
            c,
            """select 1 from pg_trigger
        where current_database()='paper' and tgrelid='public.docs'::regclass
          and tgfoid='public.enforce_doc_role()'::regprocedure
          and tgname='docs_role' and tgenabled in ('O','A')
          and strpos(pg_get_functiondef(tgfoid), :clause)>0""",
            clause="current_user='gateway' and new.kind in ('costs','model-runs','model-health')",
        )
        is not None
    )


def start_release(c, expected):
    # This is a dedicated detached connection owned by the PAPER web lifespan.
    # A losing start must close it, including on transaction rollback.
    require(expected == release_key() and schema_ready(c), "PAPER-Version oder Trigger fehlt", 503)
    require(not missing_lanes(c), "PAPER-Worker fehlen oder sind veraltet", 503)
    require(
        one(c, """select pg_try_advisory_xact_lock(:ns,1) as idle""", ns=NAMESPACE)["idle"],
        "PAPER-Transaktionen noch aktiv",
        503,
    )
    require_drained(c)
    require(
        one(
            c,
            """select pg_try_advisory_lock(:ns,0) as acquired,
                   set_config('application_name',:name,false) as name""",
            ns=NAMESPACE,
            name=label(),
        )["acquired"],
        "Andere PAPER-Freigabe aktiv",
        503,
    )


def admitted(c):
    # Separate statements: acquire the shared handover barrier before checking
    # the live owner's lock. No stale heartbeat can authorize another build.
    if not one(c, "select pg_try_advisory_xact_lock_shared(:ns,1) as ok", ns=NAMESPACE)["ok"]:
        return False
    return (
        one(
            c,
            """select 1 from pg_locks l join pg_stat_activity a using(pid)
          where current_database()='paper' and a.datname=current_database()
          and l.locktype='advisory' and l.granted and l.mode='ExclusiveLock'
          and l.classid=:ns and l.objid=0 and l.objsubid=2
          and a.usename='web' and a.application_name=:name""",
            ns=NAMESPACE,
            name=label(),
        )
        is not None
    )


def require_open(c):
    require(admitted(c), "PAPER-Verarbeitung gesperrt oder Softwarestand abweichend", 503)


def missing_lanes(c):
    """Bind each current pulse to the live session holding that exact lock."""
    missing = []
    for lane, key in LANES.items():
        if not one(
            c,
            """
            select 1 from pg_locks l join pg_stat_activity a using(pid)
            join pulses p on p.worker=:lane and p.body->>'pid'=cast(l.pid as text)
            where current_database()='paper' and a.datname=current_database()
              and l.locktype='advisory' and l.granted and l.mode='ExclusiveLock'
              and l.classid=:ns and l.objid=:key and l.objsubid=2
              and a.usename=:role and p.body->>'mode'='PAPER' and p.body->>'release'=:build
              and p.seen between clock_timestamp()-interval '30 seconds' and clock_timestamp()
        """,
            lane=lane,
            ns=NAMESPACE,
            key=key,
            role=lane.removeprefix("check-"),
            build=release_key(),
        ):
            missing.append(lane)
    return missing
