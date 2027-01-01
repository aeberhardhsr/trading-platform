from datetime import datetime, timedelta
from decimal import Decimal

from pydantic import AwareDatetime, Field

from app.core.db import Problem, allrows, dec, doc, event, job, now, put, require, sql
from app.core.domain import Bot, Params, Strict
from app.modules.operations.release import build_identity
from app.modules.research.research import Simulation, replay, windows


class Experiment(Strict):
    name: str = Field(min_length=1)
    assumption: str = Field(min_length=1)
    success: str = Field(min_length=1)
    abort: str = Field(min_length=1)
    baseline: str = Field(min_length=1)
    dataset: str = Field(min_length=1)
    bot: str
    variants: list[Params] = Field(min_length=1, max_length=50)
    max_runs: int = Field(gt=0, le=50)
    capital: Decimal = Field(gt=0)
    seconds: int = Field(gt=0, le=45)
    max_cost: Decimal = Field(ge=0)
    scheduled: AwareDatetime
    predecessor: str | None = None
    periods: list[tuple[AwareDatetime, AwareDatetime]] = Field(default_factory=list, max_length=12)
    final_test: bool = False
    execution: Simulation = Field(default_factory=Simulation)


def freeze(c, a, data, actor):
    exp = Experiment(**data)
    if exp.periods:
        windows(exp.periods)
        require(exp.periods[-1][1] <= exp.scheduled, "Abschlussfenster liegt in der Zukunft")
    require(
        not exp.final_test or (exp.periods and len(exp.variants) == 1),
        "Abschlusstest nur für eine eingefrorene Variante mit Prüfzeitraum",
    )
    bot = doc(c, a, "bots", exp.bot)
    require(bot, "Bot nicht vorhanden")
    if exp.predecessor:
        require(doc(c, a, "hypotheses", exp.predecessor), "Vorgänger fehlt")
    return dict(
        exp.model_dump(),
        author=actor,
        instance=bot,
        fee=a["policy"]["fee"],
        code=build_identity(),
        zone="UTC",
        seed=0,
    )


def dataset(c, a, b, until):
    # stamp is the opening time. A revision is usable only if seen before the run snapshot.
    rows = allrows(
        c,
        """select distinct on(stamp) stamp,body,revision,seen from ticks
 where aid=:a and symbol=:s and frame=:f and seen<=:t and stamp<:t
 order by stamp desc,revision desc limit 5000""",
        a=a["id"],
        s=b.symbol,
        f=b.frame,
        t=until,
    )
    interval = timedelta(minutes=15 if b.frame == "15m" else 60)
    bars = []
    for r in reversed(rows):
        closed = r["stamp"] + interval
        if closed <= until:
            bars.append(dict(r, stamp=closed.isoformat()))
    evidence: list[dict] = []
    for r in allrows(
        c,
        "select created,body,ref from events where aid=:a and kind='events.changed' and created<=:t order by created",
        a=a["id"],
        t=until,
    ):
        e = r["body"]["after"]
        if not e.get("expires"):
            continue
        for prior in evidence:
            if prior["id"] == r["ref"] and prior["expires"] > r["created"].isoformat():
                prior["expires"] = r["created"].isoformat()
        evidence.append(
            dict(
                id=r["ref"],
                version=r["body"]["version"],
                known=r["created"].isoformat(),
                expires=e["expires"],
                valid=r["body"]["state"] == "CONFIRMED",
                direction=e.get("direction", "UNKNOWN"),
                quality=e.get("quality", 0),
                category=e.get("category", ""),
            )
        )
    return bars, evidence


def split_history(c, a, b, job_id, data, bars):
    if not data.get("periods"):
        if bars:
            sql(c, "select pg_advisory_xact_lock(740508)")
            event(
                c,
                a,
                "experiment.window",
                dict(
                    symbol=b.symbol,
                    frame=b.frame,
                    start=bars[0]["stamp"],
                    end=bars[-1]["stamp"],
                    name="gesamt",
                ),
                job_id,
            )
        return [("gesamt", bars)], "OHNE_ABSCHLUSSTEST"
    periods = windows(
        [(datetime.fromisoformat(str(x)), datetime.fromisoformat(str(y))) for x, y in data["periods"]]
    )
    groups = []
    for i, (start, end) in enumerate(periods):
        final = i == len(periods) - 1
        if final and not data.get("final_test"):
            break
        section = [row for row in bars if start <= datetime.fromisoformat(row["stamp"]) < end]
        require(len(section) > b.params.window, "Zu wenige Kerzen im Prüfzeitraum")
        groups.append(("Abschluss" if final else "Entwicklung" if i == 0 else "Prüfung " + str(i), section))
    # Only overlapping, already viewed data on this market invalidate a blind test.
    sql(c, "select pg_advisory_xact_lock(740508)")
    start, end = periods[-1]
    used = sql(
        c,
        """select 1 from events where aid=:a and kind='experiment.window'
        and body->>'symbol'=:s and body->>'frame'=:f
        and cast(body->>'start' as timestamptz)<:end and cast(body->>'end' as timestamptz)>:start limit 1""",
        a=a["id"],
        s=b.symbol,
        f=b.frame,
        start=start,
        end=end,
    ).scalar()
    for name, section in groups:
        event(
            c,
            a,
            "experiment.window",
            dict(
                symbol=b.symbol, frame=b.frame, start=section[0]["stamp"], end=section[-1]["stamp"], name=name
            ),
            job_id,
        )
    return groups, "BEREITS_VERWENDET" if used else "ERSTMALIG_AUSGEWERTET" if data.get(
        "final_test"
    ) else "ZURÜCKGEHALTEN"


def run_backtest(c, a, j):
    import time

    data = j["body"]
    b = Bot(**data["bot"]["body"])
    bars, events = dataset(c, a, b, datetime.fromisoformat(data["until"]))
    groups, holdout = split_history(c, a, b, j["id"], data, bars)
    bars = [entry for _, batch in groups for entry in batch]
    if data.get("periods"):
        events = [e for e in events if e["known"] <= bars[-1]["stamp"]]
    capital = dec(data["capital"])
    fee = dec(data["fee"])
    start = time.monotonic()
    variants = []
    choices = data.get("variants", [b.params.model_dump()])
    for index, params in enumerate(choices):
        if index >= data.get("max_runs", 1) or time.monotonic() - start >= data.get("seconds", 45):
            variants.append({"index": index, "status": "LIMIT"})
            continue
        try:
            bot = Bot(**dict(b.model_dump(), params=params))
            folds = []
            for label, batch in groups:
                require(time.monotonic() - start < data.get("seconds", 45), "Laufzeitgrenze")
                result = replay(
                    bot, batch, capital, fee, events if bot.profile == "LAB" else [], data.get("execution")
                )
                baseline = replay(bot, batch, capital, fee, [], data.get("execution"))
                folds.append(
                    dict(
                        period=label,
                        start=batch[0]["stamp"],
                        end=batch[-1]["stamp"],
                        result=result,
                        baseline=baseline,
                        difference=result["net"] - baseline["net"],
                    )
                )
            variants.append(
                dict(
                    index=index,
                    periods=folds[:-1],
                    period=folds[-1]["period"],
                    status="DONE",
                    result=result,
                    baseline=baseline,
                    difference=result["net"] - baseline["net"],
                    retrospective=bot.profile == "LAB",
                    cost=0,
                )
            )
        except (ValueError, ArithmeticError, Problem) as exc:
            variants.append(dict(index=index, status="FAILED", reason=type(exc).__name__))
    return put(
        c,
        a,
        "backtests",
        j["id"],
        dict(inputs=data, bars=bars, events=events, variants=variants, holdout=holdout),
        "DONE" if any(r["status"] == "DONE" for r in variants) else "FAILED",
    )


def schedule_runs(c, a):
    for r in allrows(
        c, "select * from docs where kind='hypotheses' and aid=:a and state='ACTIVE'", a=a["id"]
    ):
        h = r["body"]
        if h.get("scheduled") and datetime.fromisoformat(h["scheduled"]) <= now():
            job(c, a, "replay", dict(h, bot=h["instance"], until=h["scheduled"]), "experiment-" + r["id"])
