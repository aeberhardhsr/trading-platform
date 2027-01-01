import csv
import io
import time
from datetime import timedelta

from fastapi import APIRouter, Body, Request, Response
from fastapi.responses import StreamingResponse

from app.auth.service import auth, current
from app.core.db import (
    Problem,
    account,
    allrows,
    digest,
    enc,
    engine,
    event,
    now,
    one,
    require,
    sql,
)
from app.modules.operations.release import control, switch
from app.modules.trading.book import snapshot
from app.web.actions import RESOURCES, action

router = APIRouter()
prefix = "/api/v1/"


@router.get(prefix + "health/live")
def live():
    return {"alive": True}


@router.get(prefix + "health/ready")
def ready():
    with engine().begin() as c:
        ctl = control(c)
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        require(
            a["enabled"]
            and a["state"] == "READY"
            and a["sync"]
            and now() - a["sync"] < timedelta(seconds=120),
            "Gesperrt",
            503,
        )
        return {"ready": True}


@router.post(prefix + "auth/{op}")
def authenticate(op: str, request: Request, response: Response, data: dict = Body(...)):
    return auth(request, response, op, data)


def context(request):
    with engine().begin() as c:
        return current(request, c), control(c)


def output(value, status=200):
    return Response(enc(value), status_code=status, media_type="application/json")


def query(c, a, path, request):
    q = request.query_params
    page = max(1, int(q.get("page", 1)))
    size = min(100, max(1, int(q.get("size", 20))))
    item = path.split("/")[1] if "/" in path else None
    kind = path.split("/")[0]
    if kind == "master":
        kind = "targets"
        item = None
    if kind in ("dashboard", "positions", "balances"):
        return dict(account=a, snapshot=snapshot(c, a))
    if kind == "metrics":
        from app.modules.operations.operations import metrics

        return metrics(c, a)
    if kind == "users":
        return allrows(c, "select name as id,role,enabled from users order by name")
    if kind == "sessions":
        return allrows(c, "select id,mode,state,since from accounts order by since desc")
    if kind == "pulses":
        return allrows(c, "select worker as id,seen as created,body from pulses order by worker")
    table = {
        "audit": "events",
        "discrepancies": "events",
        "orders": "orders",
        "ledger": "ledger",
        "jobs": "jobs",
        "fills": "fills",
    }.get(kind, "docs")
    args = {"aid": a["id"], "size": size, "offset": (page - 1) * size}
    cond = ["aid=:aid"]
    if table == "docs":
        cond.append("kind=:k")
        args["k"] = kind
    if kind == "discrepancies":
        cond.append("kind='reconciliation.failed'")
    if item:
        cond.append("id=:id")
        args["id"] = item
    if q.get("category") and kind in ("sources", "events", "news"):
        cond.append("body->>'category'=:category")
        args["category"] = q["category"]
    if q.get("q"):
        cond.append("cast(t as text) ilike :search")
        args["search"] = "%" + q["q"][:100] + "%"
    for key, op in [("from", ">="), ("to", "<")]:
        if q.get(key):
            cond.append(f"created {op} cast(:{key} as timestamptz)")
            args[key] = q[key]
    sort = "seq" if table in ("events", "ledger") else "created"
    direction = "asc" if q.get("sort") == "asc" else "desc"
    rows = allrows(
        c,
        f"select * from {table} t where "
        + " and ".join(cond)
        + f" order by {sort} {direction} limit :size offset :offset",
        **args,
    )
    if item:
        require(rows, "Eintrag nicht gefunden", 404)
        return rows[0]
    return rows


def read(request: Request):
    u, ctl = context(request)
    path = request.url.path[len(prefix) :]
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        if path == "settings":
            return output(dict(**ctl, account=a))
        if path == "users":
            require(u["role"] == "owner", "Eigentümer erforderlich", 403)
        if path == "datasets":
            return output(
                dict(
                    account=a["id"],
                    timestamp=now(),
                    candles=allrows(c, "select * from candles_current order by stamp,revision"),
                    filters=allrows(
                        c,
                        "select created,ref,body from events where aid=:a and kind='market.filters' order by seq",
                        a=a["id"],
                    ),
                )
            )
        if path == "export":
            return export(c, a)
        return output(query(c, a, path, request))


def safe_cell(v):
    if isinstance(v, str) and v.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + v
    return v


def export(c, a):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(["UTC", "account", "reference", "asset", "owner", "counterparty", "quantity", "kind"])
    for row in sql(
        c,
        "select created,aid,ref,asset,owner,counterparty,amount,kind from ledger where aid=:a order by seq",
        a=a["id"],
    ):
        writer.writerow([safe_cell(v) for v in row])
    return Response(
        out.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=journal.csv"},
    )


def write(request: Request, data: dict = Body(...)):
    u, ctl = context(request)
    path = request.url.path[len(prefix) :]
    h = request.headers
    token = h.get("Idempotency-Key")
    require(token and len(token) <= 128, "Idempotency-Key fehlt")
    mode = ctl["mode"]
    scope = digest([u["name"], h.get("X-Account"), h.get("X-Mode"), path, token])
    fingerprint = digest([request.method, data])
    status = (
        202
        if path
        in ("backtests", "discrepancies/cash", "reconciliations", "safety/reduce", "safety/cancel-entries")
        or path.endswith(("/cancel", "/test"))
        else 200
    )
    try:
        with engine().begin() as gate, engine(mode).begin() as c:
            locked = one(gate, "select * from control for share")
            if path == "settings/mode":
                require(u["role"] == "owner", "Eigentümer erforderlich", 403)
                prior = one(gate, "select * from commands where scope=:k", k=scope)
                if prior:
                    require(prior["hash"] == fingerprint, "Schlüssel bereits anders verwendet", 409)
                    return output(prior["response"])
            require(locked == ctl, "Modus geändert", 409)
            a = account(c)
            require(
                h.get("X-Mode") == mode
                and h.get("X-Account") == a["id"]
                and h.get("X-Generation") == str(ctl["generation"]),
                "Modus oder Konto geändert. Ansicht neu laden",
                409,
            )
            c.info.update(actor=u["name"], role=u["role"], trace=request.state.trace)
            old = one(c, "select * from commands where scope=:k", k=scope)
            if old:
                require(old["hash"] == fingerprint, "Schlüssel bereits anders verwendet", 409)
                return output(old["response"], status)
            if path == "settings/mode":
                require(u["role"] == "owner", "Eigentümer erforderlich", 403)
            else:
                result = action(c, a, u, path, data, request.method)
                event(c, a, "command." + path, dict(result=result), scope)
                sql(c, "insert into commands values(:k,:h,:r)", k=scope, h=fingerprint, r=enc(result))
                return output(result, status)
        return output(
            switch(
                data["mode"],
                ctl["generation"],
                u["name"],
                now() - u["mfa_at"] <= timedelta(minutes=5),
                (scope, fingerprint),
            )
        )
    except Problem as e:
        with engine(mode).begin() as c:
            event(c, account(c, False), "command.denied", dict(path=path, reason=str(e)), actor=u["name"])
        raise


def routes(method, paths, fn):
    for path in paths:
        router.add_api_route(prefix + path, fn, methods=[method], name=method + " " + path)


routes(
    "GET",
    RESOURCES
    + [
        "dashboard",
        "datasets",
        "positions",
        "balances",
        "performance",
        "reports",
        "backtests",
        "master/targets",
        "news",
        "events",
        "model-runs",
        "jobs",
        "jobs/{id}",
        "approvals",
        "orders",
        "orders/{id}",
        "fills",
        "ledger",
        "discrepancies",
        "alerts",
        "audit",
        "settings",
        "users",
        "sessions",
        "pulses",
        "metrics",
        "export",
    ]
    + [k + "/{id}" for k in RESOURCES],
    read,
)
routes(
    "POST",
    RESOURCES
    + [
        "fx",
        "retention",
        "events/{id}/evaluate",
        "news/{id}/analyse",
        "proposals",
        "settings/mode",
        "settings/pilot-preview",
        "settings/pilot-approve",
        "policy",
        "demo",
        "deposit",
        "paper-sessions",
        "bots/{id}/actions",
        "risk-groups/{id}/preview",
        "sources/{id}/test",
        "models/{id}/test",
        "backtests",
        "jobs/{id}/cancel",
        "approvals/{id}/decision",
        "orders/{id}/cancel",
        "safety/pause",
        "safety/cancel-entries",
        "safety/reduce",
        "safety/reduce-preview",
        "safety/resume",
        "reconciliations",
        "discrepancies/cash",
        "alerts/{id}/ack",
        "alerts/{id}/resolve",
    ],
    write,
)
routes("PATCH", [k + "/{id}" for k in RESOURCES if k != "hypotheses"], write)


@router.get(prefix + "stream")
def stream(request: Request):
    u, ctl = context(request)

    def events():
        previous = None
        for _ in range(100):
            _, cur = context(request)
            with engine(cur["mode"]).begin() as c:
                a = account(c, False)
                seq = sql(c, "select max(seq) from events").scalar()
            item = enc(
                dict(
                    mode=cur["mode"], generation=cur["generation"], account=a["id"], state=a["state"], seq=seq
                )
            )
            yield ("data: " + item if item != previous else ": alive") + "\n\n"
            previous = item
            time.sleep(3)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
