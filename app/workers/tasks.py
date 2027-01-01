import os
import time
from datetime import datetime, timedelta

import httpx

from app.core import partition
from app.core.db import (
    Problem,
    account,
    claim,
    digest,
    doc,
    enc,
    engine,
    event,
    finish,
    now,
    one,
    put,
    require,
    secret,
    sql,
)
from app.integrations.broker import reconcile
from app.integrations.connections import read_connection
from app.integrations.probes import run_check
from app.modules.research import paper_budget, paper_cloud, paper_models
from app.modules.research.research import Profile, Source, article, budget, fetch, model, model_request
from app.modules.trading.book import update_order
from app.modules.trading.planner import cycle, net

TASKS = {
    "risk": ["risk", "protect"],
    "portfolio": ["cycle"],
    "news": ["article", "feed"],
    "research": ["replay"],
    "gateway": ["model"],
    "execution": ["cancel", "sync"],
    "watchdog": ["notify"],
}


def pulse(c, role, data):
    sql(
        c,
        "insert into pulses values(:r,clock_timestamp(),:d) on conflict(worker) do update set seen=excluded.seen,body=excluded.body",
        r=role,
        d=enc(data),
    )


def telegram(client, token, channel, mode, level):
    r = client.post(
        "https://api.telegram.org/bot" + token + "/sendMessage",
        json={"chat_id": channel, "text": "Alpina " + mode + " " + level + " – Cockpit prüfen"},
        timeout=5,
    )
    r.raise_for_status()
    require(r.json().get("ok"), "Kanalfehler")


def handle(c, a, j, broker, *, owner=None):
    data = j["body"]
    task = j["task"]
    if task == "cycle":
        cycle(c, data)
    if task == "risk":
        net(c, data)
    if task == "protect":
        from app.modules.trading.protection import protect

        protect(c, a, data)
    if task == "article":
        article(c, a, data)
    if task == "feed":
        source = doc(c, a, "sources", data["id"])
        src = Source(**source["body"])
        if not data.get("test"):
            require(source["state"] == "ACTIVE", "Quelle pausiert")
        prior = doc(c, a, "fetch", source["id"])
        previous = prior["body"] if prior else {}
        status: dict[str, int] = {}
        with httpx.Client(timeout=8, trust_env=False) as client:
            saved = read_connection("hosts")
            items, delay, cursor = fetch(
                src,
                client,
                (saved["hosts"] if saved else secret("hosts")).splitlines(),
                previous.get("cursor", ""),
                status,
            )
        # Delay the ETag checkpoint until each item was handled. Store hashes only.
        complete = set(previous.get("processed", []))
        batch = {digest(row): row for row in items}
        if status.get("http") != 429:
            complete.intersection_update(batch)
        remaining = [k for k in batch if k not in complete]
        for identifier in remaining[:100]:
            item = batch[identifier]
            article(
                c,
                a,
                dict(
                    source=source["id"],
                    category=src.category,
                    official=src.official,
                    external=item.get("external"),
                    url=item.get("url", ""),
                    text=item.get("text", ""),
                    published=item.get("published"),
                    retracted=item.get("retracted") is True,
                    license=src.license,
                ),
            )
            complete.add(identifier)
        limited = status.get("http") == 429
        backlog = previous.get("backlog", 0) if limited else max(0, len(remaining) - 100)
        return put(
            c,
            a,
            "fetch",
            source["id"],
            dict(
                count=min(100, len(remaining)),
                backlog=backlog,
                processed=sorted(complete) if backlog else [],
                next=now() + timedelta(seconds=delay),
                cursor="" if backlog else cursor,
                success=previous.get("success") if status.get("http") == 429 else now(),
                errors=previous.get("errors", 0) + 1 if status.get("http") == 429 else 0,
                **status,
            ),
            "RATE_LIMIT" if limited else "CATCHING_UP" if backlog else "DONE",
            (prior or {}).get("version"),
        )
    if task == "model":
        paper = a["mode"] == "PAPER"
        profile = doc(c, a, "models", data["id"])
        if paper:
            p, item = paper_models.restore(c, a, profile, data)
        else:
            p = Profile(**profile["body"])
        breaker = doc(c, a, "model-health", profile["id"])
        if (
            breaker
            and breaker["state"] == "OPEN"
            and datetime.fromisoformat(breaker["body"]["retry"]) > now()
        ):
            require(False, "Modell vorübergehend gesperrt", 503)
        if p.provider == "OpenAI":
            require(p.price and p.price > 0, "Preisprofil fehlt")
        if paper:
            model_request(p, item)
        elif data.get("test"):
            item = dict(id="synthetic", text="Test der strukturierten Ausgabe", license="CLOUD")
        else:
            news = doc(c, a, "news", data["news"])
            require(
                profile["state"] == "ACTIVE"
                and profile["version"] == data["version"]
                and news
                and news["version"] == data["revision"]
                and news["body"].get("text"),
                "Datenfreigabe geändert",
            )
            item = dict(
                id=news["id"] + "." + str(news["version"]),
                license=news["body"]["license"],
                text=news["body"]["text"],
            )
        key = j["id"] + "-" + str(j["attempts"])
        with engine(a["mode"]).begin() as reserve_conn:
            if not paper:
                sql(reserve_conn, "select pg_advisory_xact_lock(740501)")
            cost = budget(reserve_conn, a, p, key)
        if paper:
            # Re-read after possible lock contention. Keep the reservation on any ambiguity.
            current = account(c, False)
            require(current and current["id"] == a["id"], "PAPER-Sitzung geändert")
            fresh = doc(c, a, "models", data["id"])
            require(fresh and fresh["version"] == profile["version"], "Modellprofil geändert")
            p, item = paper_models.restore(c, a, fresh, data)
        start = time.monotonic()
        with httpx.Client(trust_env=False) as client:
            local = None
            token = None
            if p.provider == "Ollama":
                local = read_connection("ollama")
            else:
                cloud = read_connection("openai") if p.cloud else None
                token = cloud["token"] if cloud else secret("openai") if p.cloud else None
            if paper:
                with engine("PAPER").begin() as dispatch:
                    final, item = paper_cloud.locked_dispatch(dispatch, a, data, item)
                    require(final == p, "Modellprofil vor Versand geändert")

                    def before_send():
                        if owner:
                            partition.check_lane(c, owner)
                            partition.require_open(dispatch)
                        paper_budget.before_send(dispatch, a, cost, p)

                    result, tokens = model(
                        p,
                        item,
                        client,
                        token,
                        ollama=local,
                        before_send=before_send,
                    )
            elif p.provider == "Ollama":
                result, tokens = model(p, item, client, ollama=local)
            else:
                result, tokens = model(p, item, client, token)
        if breaker:
            put(c, a, "model-health", profile["id"], dict(failures=0), "CLOSED", breaker["version"])
        metadata = {}
        if paper:
            actual = paper_budget.settle(c, a, cost, tokens, p)
            metadata = dict(
                task=p.task,
                inputs=item["refs"],
                validation="VALID",
                actual=actual,
                estimate=cost["body"]["estimate"],
                contract="paper-v1",
            )
        else:
            put(
                c,
                a,
                "costs",
                key,
                dict(cost["body"], actual=tokens * (p.price or 0)),
                "DONE",
                cost["version"],
            )
        return put(
            c,
            a,
            "model-runs",
            key,
            dict(
                **metadata,
                profile=profile,
                test=bool(data.get("test")),
                schema_revision=p.schema_revision,
                ref=item["id"],
                result=result,
                tokens=tokens,
                seconds=time.monotonic() - start,
            ),
        )
    if task == "replay":
        from app.modules.research.lab import run_backtest

        return run_backtest(c, a, j)
    if task == "sync":
        if data.get("correction"):
            from app.modules.trading.dispute import apply_cash_review

            return apply_cash_review(c, a, broker, data)
        if broker:
            return reconcile(c, broker)
        require(a["mode"] == "PAPER", "Zugang nicht konfiguriert")
        sql(c, "update accounts set sync=now() where current_run")
    if task == "cancel":
        o = one(c, "select * from orders where id=:i and aid=:a", i=data["id"], a=a["id"])
        if not o or o["state"] != "CANCEL_PENDING":
            return "Keine offene Anforderung"
        if broker:
            if j["attempts"] == 1:
                broker.cancel(o)
            return reconcile(c, broker)
        require(a["mode"] == "PAPER", "Zugang nicht konfiguriert")
        update_order(c, o["id"], "CANCELED", [], o["filled"])
    if task == "notify":
        alert = doc(c, a, "alerts", data["key"])
        if not alert or alert["state"] != "OPEN":
            return "Quittiert"
        try:
            saved = read_connection("telegram")
            token, channel = (saved["token"], saved["channel"]) if saved else secret("telegram").splitlines()
        except FileNotFoundError:
            return "Telegram nicht konfiguriert"
        with httpx.Client(trust_env=False) as client:
            telegram(client, token, channel, a["mode"], data["level"])
    return "OK"


def work(c, role, broker=None, *, checks_only=False, owner=None):
    lane = "check-" + role if checks_only else role
    if role in partition.PARTITIONED and os.getenv("DB_ROLE") in partition.PARTITIONED:
        require(owner and os.environ["DB_ROLE"] == role, "Worker ohne Zuständigkeit", 503)
    with c.begin():
        if owner:
            require(owner[1] == lane and owner[0] in partition.modes(role), "Falscher Worker", 503)
            partition.check_lane(c, owner)
            if owner[0] == "PAPER" and not partition.admitted(c):
                return False
        j = claim(c, [lane] if checks_only else TASKS[role])
    if not j:
        return False
    try:
        with c.begin():
            probe = j["task"].startswith("check-")
            a = account(c, not probe and role not in ("research", "news", "watchdog", "gateway"))
            # Hold the claimed row until its effects commit. Other claimants skip it even after expiry.
            if not one(
                c,
                "select id from jobs where id=:j and token=:token and status='WORKING' and lease>now() for update",
                j=j["id"],
                token=j["token"],
            ):
                return True
            if owner:
                partition.check_lane(c, owner)
                require(a["mode"] == owner[0], "Falsches Konto", 503)
                if owner[0] == "PAPER":
                    partition.require_open(c)
            if a["id"] != j["aid"]:
                finish(c, j, "Alte Sitzung")
                return True
            c.info["trace"] = j["id"]
            result = run_check(c, a, j) if probe else handle(c, a, j, broker, owner=owner)
            finish(c, j, result)
    except Exception as e:
        print(role, j["task"], type(e).__name__, getattr(getattr(e, "orig", None), "sqlstate", ""))
        with c.begin():
            if owner:
                partition.check_lane(c, owner)
                if owner[0] == "PAPER":
                    partition.require_open(c)
            reason = str(e) if isinstance(e, Problem) else type(e).__name__
            if j["task"] == "feed":
                a = account(c, False)
                if a["id"] == j["aid"]:
                    key = j["body"]["id"]
                    last = doc(c, a, "fetch", key)
                    data = (last or {}).get("body", {})
                    put(
                        c,
                        a,
                        "fetch",
                        key,
                        dict(
                            data,
                            errors=data.get("errors", 0) + 1,
                            next=now() + timedelta(seconds=30 * j["attempts"]),
                            reason=reason,
                        ),
                        "FAILED",
                        (last or {}).get("version"),
                    )
            if j["task"] == "model":
                a = account(c, False)
                key = j["body"]["id"]
                if a["id"] == j["aid"] and reason != "Modell vorübergehend gesperrt":
                    old = doc(c, a, "model-health", key)
                    failures = (old or {}).get("body", {}).get("failures", 0) + 1
                    put(
                        c,
                        a,
                        "model-health",
                        key,
                        dict(failures=failures, retry=now() + timedelta(seconds=60), reason=reason),
                        "OPEN" if failures >= 3 else "DEGRADED",
                        (old or {}).get("version"),
                    )
                event(
                    c,
                    account(c, False),
                    "model.failed",
                    dict(profile=j["body"].get("id"), attempt=j["attempts"], reason=reason),
                    j["id"],
                )
            finish(c, j, reason, True)
            event(c, account(c, False), "job.error", dict(task=j["task"], reason=reason), j["id"])
    return True
