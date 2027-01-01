"""Server-selected PAPER endpoints behind the existing same-origin web process."""

import os
import re
from contextlib import asynccontextmanager

import httpx
from fastapi.responses import RedirectResponse, Response
from starlette.concurrency import run_in_threadpool

from app.auth.service import current
from app.core import partition
from app.core.db import Problem, account, engine, one, require
from app.modules.operations.release import control

PAGES = {"/news", "/sources", "/research", "/backtesting", "/performance"}
ASSET = re.compile(r"/paper-assets/([0-9a-f]{64})/((?:js|css)/[a-zA-Z0-9_-]+\.(?:js|css)|favicon\.svg)")
KEY = r"[A-Za-z0-9_-]{1,128}"
API = {
    "GET": rf"(?:models|sources|hypotheses|jobs)(?:/{KEY})?|news|reports|backtests|model-runs|paper-cloud(?:/(?:reports|hypotheses|backtests)/{KEY})?",
    "POST": rf"(?:models|sources)(?:/{KEY}/test)?|(?:news|hypotheses|backtests|reports)/{KEY}/analyse|paper-cloud/(?:grant|revoke)",
    "PATCH": rf"(?:models|sources)/{KEY}",
}


def delegated(request):
    path = request.url.path
    if request.method == "GET" and (
        path in PAGES
        or (path == "/settings" and request.query_params.get("tab") == "models")
        or ASSET.fullmatch(path)
    ):
        return True
    return bool(
        path.startswith("/api/v1/")
        and request.method in API
        and re.fullmatch(API[request.method], path.removeprefix("/api/v1/"))
    )


@asynccontextmanager
async def lifespan(app):
    scope = os.getenv("WEB_SCOPE")
    if os.getenv("DB_ROLE") == "web":
        require(scope in ("front", "paper"), "Webbereich fehlt", 503)
    expected = os.getenv("PAPER_RELEASE")
    if scope == "paper" and expected:
        with engine().connect() as c:
            c.detach()
            with c.begin():
                partition.start_release(c, expected)
            yield
    else:
        yield


def destination(request):
    with engine().begin() as c:
        current(request, c)
        ctl = control(c)
        require(ctl and ctl["mode"] in ("PAPER", "TESTNET", "LIVE"), "Modus unklar", 503)
        aid = account(c, False)["id"] if ctl["mode"] == "PAPER" else None
        return ctl, aid


def verify_route(request, ctl):
    if os.getenv("WEB_SCOPE") == "paper":
        require(
            ctl["mode"] == "PAPER" and request.headers.get("X-Route-Generation") == str(ctl["generation"]),
            "PAPER-Modus geändert",
            409,
        )
    elif os.getenv("WEB_SCOPE") == "front":
        path = request.url.path
        if delegated(request):
            require(
                ctl["mode"] != "PAPER" and getattr(request.state, "selected", None) == ctl,
                "Ansicht neu laden",
                409,
            )
        elif ctl["mode"] == "PAPER" and path.startswith("/api/v1/"):
            # A path parameter accepted by the framework but outside the
            # forwarding allowlist must never fall back to the local writer.
            root = path.removeprefix("/api/v1/").split("/")[0]
            require(
                root not in ("models", "sources", "paper-cloud", "news") and not path.endswith("/analyse"),
                "Ungültige PAPER-Route",
                404,
            )


def verify_account(request, ctl, c, a):
    if os.getenv("WEB_SCOPE") == "paper":
        require(
            ctl == one(c, "select * from control for share")
            and a["mode"] == "PAPER"
            and a["id"] == request.headers.get("X-Route-Account")
            and one(c, "select id from accounts where current_run and id=:aid for share", aid=a["id"]),
            "PAPER-Konto geändert",
            409,
        )


async def route(request, call_next):
    scope = os.getenv("WEB_SCOPE")
    path = request.url.path
    asset = ASSET.fullmatch(path)
    if scope == "paper":
        if path == "/api/v1/health/live":
            return await call_next(request)
        require(delegated(request), "Unbekannte PAPER-Route", 404)
        if asset:
            require(asset[1] == partition.release_key(), "Veraltete Oberfläche", 409)
            request.scope["path"] = "/static/" + asset[2]
        elif request.method != "GET" and path != "/api/v1/paper-cloud/revoke":
            require(
                request.headers.get("X-Paper-Release") == partition.release_key(),
                "Softwarestand geändert. Ansicht neu laden",
                409,
            )
        return await call_next(request)
    if scope != "front" or not delegated(request):
        return await call_next(request)

    try:
        ctl, aid = await run_in_threadpool(destination, request)
    except Problem as exc:
        if exc.status == 401 and not path.startswith("/api/"):
            return RedirectResponse("/login")
        raise
    if ctl["mode"] != "PAPER":
        require(not asset, "Kein PAPER-Modus", 409)
        request.state.selected = ctl
        return await call_next(request)

    # Only loopback in the front container's network namespace. Do not forward
    # client routing headers, Host, proxy headers, or a user-provided target.
    headers = {
        k: v
        for k, v in request.headers.items()
        if k.lower()
        in {
            "cookie",
            "content-type",
            "x-csrf",
            "x-account",
            "x-mode",
            "x-generation",
            "x-paper-release",
            "idempotency-key",
            "x-list-only",
        }
    }
    headers.update({"x-route-account": aid, "x-route-generation": str(ctl["generation"])})
    url = httpx.URL("http://127.0.0.1:8001").copy_with(path=path, query=request.scope["query_string"] or None)
    try:
        async with httpx.AsyncClient(trust_env=False, timeout=30, follow_redirects=False) as client:
            response = await client.request(
                request.method, url, headers=headers, content=await request.body()
            )
    except httpx.HTTPError:
        raise Problem("PAPER-Webdienst nicht verfügbar", 503) from None
    allowed = {k: v for k, v in response.headers.items() if k in ("content-type", "location")}
    return Response(response.content, response.status_code, headers=allowed)
