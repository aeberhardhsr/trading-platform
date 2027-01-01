import hashlib
import json
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from sqlalchemy import URL, create_engine, text

MODES = ("PAPER", "LIVE", "TESTNET")


def now():
    return datetime.now(timezone.utc)


def uid():
    return uuid.uuid4().hex


def enc(x):
    return json.dumps(x, sort_keys=True, default=str, ensure_ascii=False)


def digest(x):
    return hashlib.sha256(enc(x).encode()).hexdigest()


def secret(k):
    return (Path(os.getenv("SECRET_DIR", "/run/keys")) / k).read_text().strip()


def engine(mode="PAPER"):
    from app.core.partition import PARTITIONED, modes

    user = os.environ["DB_ROLE"]
    if user in PARTITIONED:
        require(mode in modes(user), "Datenbank ausserhalb des Betriebsbereichs", 503)
    if user == "web" and os.getenv("WEB_SCOPE") == "paper":
        require(mode == "PAPER", "Nur PAPER erlaubt", 503)
    require(mode in (*MODES, "postgres"), "Unbekannte Datenbank", 503)
    return _engine(user, mode)


@lru_cache
def _engine(user, mode):
    db = create_engine(
        URL.create(
            "postgresql+psycopg",
            username=user,
            password=secret(user),
            host=os.getenv("DB_HOST", "db"),
            port=int(os.getenv("DB_PORT", "5432")),
            database=mode.lower(),
        ),
        pool_pre_ping=True,
        pool_size=5,
    )
    from sqlalchemy import event as hooks

    @hooks.listens_for(db, "checkout")
    def clear_info(connection, record, proxy):
        record.info.clear()

    return db


def sql(c, query, **params):
    return c.execute(text(query), params)


def one(c, query, **params):
    row = sql(c, query, **params).mappings().first()
    return dict(row) if row else None


def allrows(c, query, **params):
    return [dict(x) for x in sql(c, query, **params).mappings()]


def account(c, lock=True):
    return one(c, "select * from accounts where current_run" + (" for update" if lock else ""))


def require(test, msg, status=422):
    if not test:
        raise Problem(msg, status)


class Problem(Exception):
    def __init__(self, msg, status=422):
        super().__init__(msg)
        self.status = status


class StepUpRequired(Problem):
    def __init__(self):
        super().__init__("Für diese Aktion ist eine aktuelle MFA-Bestätigung erforderlich.", 403)


def event(c, a, kind, data, ref=None, actor=None):
    ref = ref or uid()
    values = dict(
        id=uid(),
        kind=kind,
        actor=actor or c.info.get("actor", os.getenv("DB_ROLE")),
        aid=a["id"],
        mode=a["mode"],
        ver=a["version"],
        ref=str(ref),
        trace=c.info.get("trace", ref),
        body=enc(data),
    )
    sql(
        c,
        "insert into events(id,kind,actor,aid,mode,version,ref,trace,body,checksum) values(:id,:kind,:actor,:aid,:mode,:ver,:ref,:trace,:body,:checksum)",
        checksum=digest(values),
        **values,
    )
    return ref


def job(c, a, task, data, key=None):
    if a["mode"] == "PAPER" and os.getenv("DB_ROLE") in ("web", "scheduler"):
        from app.core.partition import TASKS, require_open

        if task in TASKS:
            require_open(c)
    key = key or uid()
    sql(
        c,
        "insert into jobs(id,aid,task,body) values(:id,:aid,:t,:b) on conflict do nothing",
        id=key,
        aid=a["id"],
        t=task,
        b=enc(data),
    )
    return key


def claim(c, tasks):
    return one(
        c,
        """update jobs set status='WORKING', lease=now()+interval '60 seconds',attempts=attempts+1,token=:token
 where id=(select id from jobs where task=any(:tasks) and status in ('PENDING','WORKING') and lease<=now() order by created limit 1 for update skip locked) returning *""",
        tasks=tasks,
        token=uid(),
    )


def finish(c, j, result, error=False):
    sql(
        c,
        """update jobs set status=:s,result=:r,lease=now()+interval '30 seconds' * attempts where id=:i and token=:tok and status='WORKING'""",
        s=("FAILED" if j["attempts"] >= 4 else "PENDING") if error else "DONE",
        r=enc(result),
        i=j["id"],
        tok=j["token"],
    )


def dec(n):
    try:
        x = Decimal(str(n))
        require(
            x.is_finite() and abs(x) < Decimal("1e20") and int(x.as_tuple().exponent) >= -64,
            "Zahl ausserhalb des Bereichs",
        )
        return x
    except (ValueError, ArithmeticError):
        raise Problem("Ungültige Dezimalzahl") from None


def doc(c, a, kind, i):
    return one(c, "select * from docs where aid=:a and kind=:k and id=:i", a=a["id"], k=kind, i=i)


def docs(c, a, kind):
    return allrows(c, "select * from docs where aid=:a and kind=:k order by id", a=a["id"], k=kind)


def put(c, a, kind, i, data, state="ACTIVE", version=None):
    prev = doc(c, a, kind, i)
    require(
        (prev or {}).get("version") == version,
        f"Versionskonflikt. Aktuell {(prev or {}).get('version')}",
        409,
    )
    sql(
        c,
        """insert into docs(aid,kind,id,body,state) values(:a,:k,:i,:b,:s)
 on conflict(aid,kind,id) do update set body=excluded.body,state=excluded.state,version=docs.version+1,created=now()""",
        a=a["id"],
        k=kind,
        i=i,
        b=enc(data),
        s=state,
    )
    if kind == "model-runs" and a["mode"] == "PAPER":
        # Translations and summaries may contain source text. Keep them out of the audit stream.
        data = {k: v for k, v in data.items() if k not in ("profile", "result")}
        if prev:
            prev = {k: v for k, v in prev.items() if k != "body"}
    if kind in ("events", "news"):
        data = {k: v for k, v in data.items() if k not in ("sample", "text")}
        if prev:
            prev = dict(prev, body={k: v for k, v in prev["body"].items() if k not in ("sample", "text")})
    event(c, a, kind + ".changed", dict(before=prev, after=data, state=state, version=(version or 0) + 1), i)
    return doc(c, a, kind, i)
