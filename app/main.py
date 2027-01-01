from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.core.config import APP_DIR, LOCAL_HOSTS, PUBLIC_ORIGIN
from app.core.db import Problem, StepUpRequired, uid
from app.web.partition import lifespan, route
from app.web.routers import api, pages

app = FastAPI(lifespan=lifespan, title="Alpina · Spot", version="1.0", docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")


@app.middleware("http")
async def headers(request, call_next):
    request.state.trace = uid()
    try:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            origin = request.headers.get("origin")
            expected = (
                str(request.base_url).rstrip("/") if request.url.hostname in LOCAL_HOSTS else PUBLIC_ORIGIN
            )
            if origin is not None and (not expected or origin != expected):
                raise Problem("Unzulässiger Ursprung", 403)
        r = await route(request, call_next)
    except Exception as e:
        r = failure(request, e)
    r.headers.update(
        {
            "Content-Security-Policy": "default-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "no-store",
            "X-Request-ID": request.state.trace,
        }
    )
    return r


def failure(request, e):
    code = (
        e.status
        if isinstance(e, Problem)
        else 409
        if isinstance(e, IntegrityError)
        else 503
        if isinstance(e, SQLAlchemyError)
        else 422
        if isinstance(e, (KeyError, TypeError, ValueError, ValidationError, RequestValidationError))
        else 500
    )
    msg = (
        str(e)
        if isinstance(e, Problem)
        else {409: "Eintrag bereits vorhanden", 503: "Datenbank nicht verfügbar", 422: "Eingaben prüfen"}.get(
            code, "Interner Fehler"
        )
    )
    fields = (
        [".".join(map(str, r["loc"])) for r in e.errors()]
        if isinstance(e, (ValidationError, RequestValidationError))
        else []
    )
    return JSONResponse(
        dict(
            code="MFA_REQUIRED" if isinstance(e, StepUpRequired) else f"DESK_{code}",
            message=msg,
            correlation=request.state.trace,
            fields=fields,
            retry=code in (429, 503),
        ),
        status_code=code,
    )


for cls in (Problem, RequestValidationError, ValidationError, IntegrityError, SQLAlchemyError):
    app.add_exception_handler(cls, failure)

app.include_router(api.router)
app.include_router(pages.router)
