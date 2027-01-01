"""Explicit owner decisions. No financial defaults on external accounts."""

from decimal import Decimal
from typing import Literal

from pydantic import AwareDatetime, Field, model_validator

from app.core.db import account, dec, digest, doc, enc, engine, event, now, one, put, require, sql, uid
from app.core.domain import Bot, Group, Strict
from app.modules.operations.release import build_identity
from app.modules.trading.book import book, pending, state


class Validation(Strict):
    registered: AwareDatetime
    started: AwareDatetime
    ended: AwareDatetime
    min_days: int = Field(gt=0)
    min_decisions: int = Field(gt=0)
    decisions: int = Field(ge=0)
    max_loss: Decimal = Field(gt=0)
    observed_loss: Decimal = Field(ge=0)
    stressed_net: Decimal
    benchmark: Decimal
    phases: list[str] = Field(min_length=2)

    @model_validator(mode="after")
    def passing(self):
        require(self.registered < self.started < self.ended <= now(), "Vorabregistrierung fehlt")
        require(
            (self.ended - self.started).days >= self.min_days and self.decisions >= self.min_decisions,
            "Stichprobe zu klein",
        )
        require(
            self.observed_loss < self.max_loss and self.stressed_net >= self.benchmark,
            "Verlust- oder Kostenstress verletzt",
        )
        return self


class Pilot(Strict):
    mode: Literal["TESTNET", "LIVE"]
    account: str
    uid: str = Field(min_length=1)
    symbol: str
    bot: Bot
    group: Group
    expires: AwareDatetime
    cap: Decimal = Field(gt=0)
    reserve: Decimal = Field(ge=0)
    percent: Decimal = Field(ge=0, lt=1)
    asset: Decimal = Field(gt=0)
    cluster: Decimal = Field(gt=0)
    buffer: Decimal = Field(ge=0)
    fee: Decimal = Field(gt=0, lt=1)
    deviation: Decimal = Field(gt=0, lt=1)
    spread: Decimal = Field(gt=0, lt=1)
    max_age: int = Field(gt=0)
    filter_age: int = Field(gt=0)
    drift: Decimal = Field(gt=0)
    loss: Decimal = Field(gt=0)
    drawdown: Decimal = Field(gt=0, lt=1)
    tolerance: dict[str, Decimal]
    initial_usdt: Decimal = Field(ge=0)
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")
    rights: str = Field(min_length=5)
    operations: str = Field(min_length=5)
    abort: str = Field(min_length=5)
    reason: str = Field(min_length=5)
    protection: Literal["STOP_LOSS_LIMIT"]
    testnet: str | None = None
    history: str | None = None
    paper: str | None = None
    criteria: Validation | None = None

    @model_validator(mode="after")
    def validate_release(self):
        require(
            self.account.startswith(self.mode.lower() + "-") and self.expires > now(),
            "Kontobindung oder Ablauf ungültig",
        )
        require(
            self.group.symbols == [self.symbol]
            and self.bot.symbol == self.symbol
            and self.group.strategies == [self.bot.strategy]
            and self.bot.group == "pilot",
            "Genau ein Paar und eine Strategie erforderlich",
        )
        require(
            self.bot.budget <= self.cap
            and self.bot.profile != "LAB"
            and self.group.limit <= self.cap
            and all(v >= 0 for v in self.tolerance.values()),
            "Pilotgrenzen ungültig",
        )
        require(
            self.mode == "TESTNET" or all((self.criteria, self.testnet, self.history, self.paper)),
            "Historie, PAPER, Testnet und Vorabkriterien erforderlich",
        )
        return self


def stage(user, data):
    p = Pilot(**data)
    with engine(p.mode).begin() as c:
        a = account(c)
        require(
            a["id"] == p.account and not a["enabled"] and not pending(c, a),
            "Zielkonto aktiv oder Aufträge offen",
            409,
        )
        key = uid()
        envelope = dict(profile=data, build=build_identity(), account_version=a["version"])
        sql(
            c,
            "insert into pilot_drafts values(:k,:d,:m,now(),:b,:u)",
            k=key,
            d=digest(envelope),
            m=p.mode,
            b=enc(envelope),
            u=user["name"],
        )
        return dict(
            id=key,
            mode=p.mode,
            previous=a["policy"].get("cap"),
            limit=p.cap,
            bot=p.bot.name,
            symbol=p.symbol,
            expires=p.expires,
            impact="Neue Regelversion, Aktivierung erst nach Abgleich",
            digest=digest(envelope),
            build=build_identity(),
        )


def approve(user, data):
    mode = data["mode"]
    require(mode in ("LIVE", "TESTNET"), "Unzulässiges Konto")
    with engine(mode).begin() as c:
        a = account(c)
        draft = one(
            c, "select * from pilot_drafts where id=:i and created>now()-interval '5 minutes'", i=data["id"]
        )
        require(
            draft and draft["digest"] == data["digest"] and draft["actor"] == user["name"],
            "Vorschau abgelaufen",
            409,
        )
        envelope = draft["body"]
        require(
            envelope.get("build") == build_identity() and envelope.get("account_version") == a["version"],
            "Software oder Konto geändert, Vorschau erneuern",
            409,
        )
        p = Pilot(**envelope["profile"])
        require(
            not a["enabled"]
            and not pending(c, a)
            and not a["hard"]
            and not doc(c, a, "releases", draft["id"]),
            "Pilot gesperrt",
            409,
        )
        require(p.account == a["id"] and (not a["policy"] or a["policy"]["uid"] == p.uid), "Falsches Konto")
        require(
            not one(
                c,
                "select 1 from ledger where aid=:a and asset<>'USDT' group by asset having sum(amount)<>0",
                a=a["id"],
            ),
            "Offene Position vor Regelwechsel",
        )
        for kind, body, status in [
            ("bots", p.bot.model_dump(), "WARMING_UP"),
            ("risk-groups", p.group.model_dump(), "ACTIVE"),
        ]:
            old = doc(c, a, kind, "pilot")
            put(c, a, kind, "pilot", body, status, (old or {}).get("version"))
        policy = dict(
            p.model_dump(exclude={"bot", "group"}),
            bot="pilot",
            revision=p.bot.revision,
            limits=draft["digest"],
            build=build_identity(),
            owner=user["name"],
            pilot=draft["id"],
        )
        sql(c, "update accounts set policy=:p,version=version+1,sync=null where current_run", p=enc(policy))
        state(c, a, "SYNCING", "Verbindungstest und Kontenabgleich ausstehend")
        put(
            c,
            a,
            "releases",
            draft["id"],
            dict(policy=policy, before=a["policy"], actor=user["name"]),
            "APPROVED",
        )
        return {"id": draft["id"], "state": "SYNCING"}


def verify_connection(c, a, broker):
    p = a["policy"]
    info = broker.call("GET", "account")
    require(
        str(info["uid"]) == p["uid"] and info["canTrade"] and info["accountType"] == "SPOT",
        "Falsches Konto oder fehlende Spot-Rechte",
    )
    if a["mode"] == "LIVE":
        rights = broker.permissions()
        require(
            rights.get("ipRestrict")
            and rights.get("enableSpotAndMarginTrading")
            and not any(
                rights.get(k, True)
                for k in (
                    "enableWithdrawals",
                    "enableInternalTransfer",
                    "enableMargin",
                    "enableFutures",
                    "permitsUniversalTransfer",
                )
            ),
            "Schlüsselrechte nicht zulässig",
        )
    if not one(c, "select 1 from ledger where aid=:a", a=a["id"]):
        actual = sum(dec(r["free"]) for r in info["balances"] if r["asset"] == "USDT")
        require(actual == dec(p["initial_usdt"]), "Startsaldo stimmt nicht überein")
        book(c, a, "opening", "USDT", actual, "flow", other="external")
    event(c, a, "access.verified", dict(pilot=p["pilot"]))
