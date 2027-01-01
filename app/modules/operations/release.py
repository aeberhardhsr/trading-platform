from datetime import datetime, timedelta
from functools import cache
from hashlib import sha256
from pathlib import Path

from app.core.db import StepUpRequired, account, dec, enc, engine, event, now, one, put, require, sql, uid
from app.core.domain import TEMPLATES, Group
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
    elif initial["mode"] == "PAPER":
        sql(c, "update accounts set sync=now() where current_run")
        state(c, a, "READY", "Virtuelles Konto synchronisiert")
    elif initial["enabled"]:
        state(c, a, "PAUSED", "Nach Neustart abgleichen und freigeben")


def defaults(c, a):
    require(a["mode"] == "PAPER", "Nur für virtuelle Konten")
    p = dict(
        cap="8000",
        reserve="2000",
        percent="0",
        buffer="50",
        asset="4000",
        cluster="8000",
        fee=".001",
        deviation=".01",
        max_age=60,
        filter_age=86400,
        spread=".01",
        drift=2,
        loss="500",
        drawdown=".15",
    )
    sql(c, "update accounts set policy=:p where id=:i", p=enc(p), i=a["id"])
    a["policy"] = p
    for key, name, weight in [
        ("safe", "Defensiv", ".50"),
        ("normal", "Ausgewogen", ".35"),
        ("growth", "Dynamisch", ".15"),
    ]:
        g = Group(
            name=name,
            weight=dec(weight),
            limit=8000 * dec(weight),
            positions=10,
            asset=dec(4000),
            risk=dec(500),
            loss=dec(500),
            drawdown=dec(".15"),
            turnover=dec(50000),
            cooldown=30,
            phase_factors={
                "NORMAL": dec(1),
                "ILLIQUID": dec(0),
                "VOLATILE": dec(".5"),
                "UNKNOWN": dec(0),
                "TREND": dec(1),
            },
            symbols=["BTCUSDT", "ETHUSDT"],
            strategies=list(TEMPLATES),
        )
        put(c, a, "risk-groups", key, g.model_dump())


def new_run(c, a, reason):
    require(a["mode"] != "LIVE", "Kein Live-Reset")
    pause(c, a, reason)
    sql(c, "update accounts set current_run=false,enabled=false where id=:i", i=a["id"])
    sql(
        c,
        "insert into accounts(id,mode,enabled,state,reason,sync,sender) values(:i,:m,:e,:s,:r,now(),:epoch)",
        i=a["mode"].lower() + "-" + uid()[:10],
        m=a["mode"],
        e=a["enabled"] and a["mode"] == "PAPER",
        s="READY" if a["mode"] == "PAPER" else "BLOCKED",
        r=reason,
        epoch=a["sender"],
    )
    a = account(c)
    if a["mode"] == "PAPER":
        defaults(c, a)
    return a


def checks(a, at):
    p = a["policy"]
    if a["mode"] == "PAPER":
        return []
    fields = dict(
        account="Kontokennung",
        symbol="Handelspaar",
        cap="Kapitalgrenze",
        bot="Pilot-Bot",
        revision="Regelversion",
        expires="Ablauf",
        owner="Eigentümerfreigabe",
        rights="Schlüsselrechte und IP-Prüfung",
        protection="Schutzauftrag",
        abort="Abbruchkriterien",
        operations="Notfallweg",
        limits="Risikoprüfung",
        fingerprint="Schlüsselabgleich",
    )
    if a["mode"] == "LIVE":
        fields.update(
            testnet="Testnet-Nachweis",
            history="Historische Prüfung",
            paper="Paper-Nachweis",
            criteria="Vorabkriterien",
            pilot="Pilotentscheid",
        )
    errors = [label for key, label in fields.items() if not p.get(key)]
    if p.get("build") != build_identity():
        errors.append("Softwarestand neu freigeben")
    if not a["sync"] or at - a["sync"] >= timedelta(seconds=120):
        errors.append("Aktueller Kontenabgleich")
    if a["hard"]:
        errors.append(a["reason"])
    if p.get("expires") and datetime.fromisoformat(p["expires"]) <= at:
        errors.append("Freigabe abgelaufen")
    if dec(p.get("cap", 0)) <= 0:
        errors.append("Kein Kapital freigegeben")
    if p.get("account") != a["id"]:
        errors.append("Kontobindung")
    if not isinstance(p.get("symbol"), str) or not p.get("symbol", "").endswith("USDT"):
        errors.append("Genau ein Spot-Paar")
    return errors


def control(c, lock=False):
    return one(c, "select * from control" + (" for update" if lock else ""))


def switch(target, generation, actor, fresh, command=None):
    require(target in ("PAPER", "LIVE", "TESTNET"), "Unbekannter Modus")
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
        if target != "PAPER":
            if not fresh:
                raise StepUpRequired()
            with engine(target).begin() as c:
                a = account(c)
                errors = checks(a, now())
                require(not errors, "Freigabe fehlt – " + ", ".join(errors), 409)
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
    # A crash here leaves both disabled. Resume requires explicit reconciliation.
    with engine().begin() as central:
        if control(central, True) != result:
            return control(central)
        with engine(target).begin() as c:
            a = account(c)
            require(not checks(a, now()), "Abgleich wiederholen", 409)
            sql(c, "update accounts set enabled=true where current_run")
            if not a["hard"] and (a["reason"].startswith("Moduswechsel") or a["state"] == "SYNCING"):
                state(c, a, "READY", "Modus bestätigt")
            event(c, a, "mode.activated", result, actor=actor)
    return result
