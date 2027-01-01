import csv
import io
import os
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
from app.integrations.connections import save_connection
from app.integrations.probes import queue_check
from app.modules.operations.release import control, switch
from app.modules.trading.book import snapshot
from app.web.actions import RESOURCES, action
from app.web.partition import verify_account, verify_route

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
        user, ctl = current(request, c), control(c)
        verify_route(request, ctl)
        return user, ctl


def output(value, status=200):
    return Response(enc(value), status_code=status, media_type="application/json")


def query(c, a, path, request, listing=None, *, own_user=None):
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

    if kind == "sessions":
        return allrows(c, "select id,mode,state,since from accounts order by since desc")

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
    status = {"orders": "state", "events": "kind", "jobs": "status", "ledger": "kind", "fills": "asset"}.get(
        table, "state"
    )
    sort = "seq" if table in ("events", "ledger") else "created"
    if kind in ("users", "pulses"):
        cond = ["true"]
        if kind == "users":
            table = "(select name as id,role,enabled,case when enabled then 'Aktiv' else 'Gesperrt' end as state from users)"
            if own_user is not None:
                cond.append("id=:own")
                args["own"] = own_user
            sort = "id"
        else:
            table = "(select worker as id,seen as created,body from pulses)"
            status = "id"
    elif table == "docs":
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
        if q.get(key) and kind != "users":
            cond.append(f"created {op} cast(:{key} as timestamptz)")
            args[key] = q[key]
    current = q.get("status", "")
    if listing is not None and not item:
        counts = allrows(
            c,
            f"select {status} as label,count(*) as n from {table} t where "
            + " and ".join(cond)
            + f" group by {status} order by {status}",
            **args,
        )
        options = {r["label"]: r["n"] for r in counts}
        total = options.get(current, 0) if current else sum(options.values())
        if current:
            options.setdefault(current, 0)
        pages = max(1, (total + size - 1) // size)
        page = min(page, pages)
        args["offset"] = (page - 1) * size
        listing.update(
            page=page,
            size=size,
            total=total,
            pages=pages,
            options=options,
            first=args["offset"] + 1 if total else 0,
            last=min(page * size, total),
        )
    if current and not item:
        cond.append(f"{status}=:selected")
        args["selected"] = current
    direction = "asc" if q.get("sort") == "asc" else "desc"
    order = f"{sort} {direction}"
    if table in ("orders", "jobs", "docs") or kind == "pulses":
        order += ",id " + direction
    rows = allrows(
        c,
        f"select * from {table} t where "
        + " and ".join(cond)
        + f" order by {order} limit :size offset :offset",
        **args,
    )
    if item:
        require(rows, "Eintrag nicht gefunden", 404)
        return rows[0]
    return rows


def read(request: Request):
    u, ctl = context(request)
    path = request.url.path[len(prefix) :]
    if path == "paper-cloud" or path.startswith("paper-cloud/"):
        from app.modules.research import paper_cloud

        require(ctl["mode"] == "PAPER" and u["role"] == "owner", "Nur für PAPER-Eigentümer", 403)
        with engine("PAPER").begin() as c:
            a = account(c, False)
            verify_account(request, ctl, c, a)
            if path == "paper-cloud":
                return output(paper_cloud.outstanding(c, a, u))
            _, kind, key = path.split("/")
            return output(paper_cloud.preview(c, a, u, kind, key, request.query_params.get("profile")))
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        verify_account(request, ctl, c, a)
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
    if path.startswith("paper-cloud/") or (path.endswith("/analyse") and not path.startswith("news/")):
        require(mode == "PAPER", "Nur für PAPER", 404)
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
            verify_account(request, ctl, c, a)
            if os.getenv("WEB_SCOPE") == "paper" and path == "paper-cloud/grant":
                from app.core.partition import require_open

                require_open(c)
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
                if path == "settings/connections/test":
                    result = queue_check(c, c if mode == "PAPER" else gate, a, u, data)
                elif path == "settings/connections":
                    require(
                        data.get("provider") not in ("live", "testnet") or mode == "PAPER",
                        "Binance-Zugang nur aus PAPER ändern",
                        409,
                    )
                    result = save_connection(c if mode == "PAPER" else gate, u, data)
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
        "paper-cloud",
        "paper-cloud/{kind}/{id}",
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
        "hypotheses/{id}/analyse",
        "backtests/{id}/analyse",
        "reports/{id}/analyse",
        "paper-cloud/grant",
        "paper-cloud/revoke",
        "proposals",
        "settings/mode",
        "settings/connections",
        "settings/connections/test",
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
        initial_account = None
        for _ in range(100):
            try:
                _, cur = context(request)
            except Problem as exc:
                if exc.status != 401:
                    raise
                # HTTP headers are committed. End the existing event stream in-band.
                yield "event: session-ended\ndata: {}\n\n"
                return
            if cur != ctl:
                yield "event: session-ended\ndata: {}\n\n"
                return
            with engine(cur["mode"]).begin() as c:
                a = account(c, False)
                seq = sql(c, "select max(seq) from events").scalar()
            if initial_account is not None and initial_account != a["id"]:
                yield "event: session-ended\ndata: {}\n\n"
                return
            initial_account = a["id"]
            item = enc(
                dict(
                    mode=cur["mode"], generation=cur["generation"], account=a["id"], state=a["state"], seq=seq
                )
            )
            yield ("data: " + item if item != previous else ": alive") + "\n\n"
            previous = item
            time.sleep(3)

    return StreamingResponse(events(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"})
