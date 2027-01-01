from datetime import timedelta
from functools import cache
from hashlib import sha256
from pathlib import Path

from app.core.db import MODES, StepUpRequired, account, dec, enc, engine, event, one, require, sql, uid
from app.modules.trading.book import pause, pending, state


@cache
def build_identity():
    root = Path(__file__).resolve().parents[3]
    files = [
        *sorted((root / "app").rglob("*.py")),
        *sorted((root / "alembic" / "versions").glob("*.py")),
        root / "requirements.txt",
    ]
    checksum = sha256()
    for path in files:
        checksum.update(path.relative_to(root).as_posix().encode() + b"\0")
        checksum.update(path.read_bytes().replace(b"\r\n", b"\n") + b"\0")
    return checksum.hexdigest()


def restart(c, a):
    initial = a.copy()
    state(c, a, "STARTING", "Dienststart", initial["hard"])
    state(c, a, "SYNCING", "Bestände prüfen", initial["hard"])
    if initial["hard"] or initial["state"] in ("PAUSED", "BLOCKED", "RECOVERING"):
        state(c, a, "BLOCKED" if initial["hard"] else initial["state"], initial["reason"], initial["hard"])
    elif initial["enabled"]:
        state(c, a, "PAUSED", "Nach Neustart abgleichen und freigeben")


def new_run(c, a, reason):
    require(a["mode"] != "LIVE", "Kein Live-Reset")
    pause(c, a, reason)
    sql(c, "update accounts set current_run=false,enabled=false where id=:i", i=a["id"])
    sql(
        c,
        "insert into accounts(id,mode,enabled,state,reason,sync,sender) values(:i,:m,:e,:s,:r,null,:epoch)",
        i=a["mode"].lower() + "-" + uid()[:10],
        m=a["mode"],
        e=False,
        s="BLOCKED",
        r=reason,
        epoch=a["sender"],
    )
    return account(c)


def checks(a, at):
    p = a["policy"]
    errors = []
    if not p.get("fingerprint") or not p.get("uid"):
        errors.append("Binance-Zugang prüfen")
    if not a["sync"] or at - a["sync"] >= timedelta(seconds=120):
        errors.append("Abgleich fehlt oder veraltet")
    if any(dec(p.get(k, 0)) <= 0 for k in ("cap", "asset", "cluster", "loss", "drawdown")):
        errors.append("Kontolimiten unter Risikogruppen festlegen")
    if a["hard"]:
        errors.append(a["reason"])
    return errors


def control(c, lock=False):
    return one(c, "select * from control" + (" for update" if lock else ""))


def switch(target, generation, actor, fresh, command=None):
    require(target in MODES, "Unbekannter Modus")
    # Serialise transitions independently from database-specific commits.
    with engine().begin() as central:
        ctl = control(central, True)
        if command:
            prior = one(central, "select * from commands where scope=:k", k=command[0])
            if prior:
                require(prior["hash"] == command[1], "Schlüssel bereits anders verwendet", 409)
                return prior["response"]
        require(ctl["generation"] == generation, "Ansicht veraltet. Bitte neu laden", 409)
        if ctl["mode"] == target:
            return ctl
        if not fresh:
            raise StepUpRequired()
        old = ctl["mode"]
        with engine(old).begin() as c:
            a = account(c)
            if a["state"] == "READY":
                pause(c, a, "Moduswechsel zu " + target)
            sql(c, "update accounts set enabled=false,version=version+1 where current_run")
            event(
                c,
                a,
                "mode.suspended",
                dict(target=target, open=[x["id"] for x in pending(c, a)]),
                actor=actor,
            )
        sql(central, "update control set mode=:t,generation=generation+1", t=target)
        result = control(central)
        if command:
            sql(central, "insert into commands values(:k,:h,:r)", k=command[0], h=command[1], r=enc(result))
        # Selecting an environment never enables entries. Only safety/resume may do that.
        return result
