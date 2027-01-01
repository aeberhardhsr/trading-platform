import json

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import APP_DIR, local_setup
from app.core.db import Problem, account, allrows, doc, engine, now, one, require
from app.core.domain import TEMPLATES
from app.modules.operations.release import checks
from app.modules.trading.book import snapshot
from app.web.routers.api import context, query

router = APIRouter()
templates = Jinja2Templates(directory=APP_DIR / "templates")
pages = {
    "dashboard": "Cockpit",
    "portfolio": "Portfolio",
    "bots": "Bots",
    "master": "Hauptbot",
    "risk-groups": "Risikogruppen",
    "strategies": "Strategien",
    "sources": "Quellen",
    "news": "Nachrichten",
    "intelligence": "Ereignisse",
    "research": "Forschung",
    "backtesting": "Backtests",
    "paper-trading": "Paper Trading",
    "approvals": "Freigaben",
    "orders": "Aufträge",
    "ledger": "Journal",
    "reconciliation": "Abgleich",
    "performance": "Performance",
    "models": "Modelle",
    "alerts": "Alarme",
    "audit": "Audit",
    "operations": "Betrieb",
    "settings": "Einstellungen",
}
mapping = {
    "master": "targets",
    "intelligence": "events",
    "research": "hypotheses",
    "backtesting": "jobs",
    "paper-trading": "performance",
    "reconciliation": "discrepancies",
    "operations": "pulses",
    "portfolio": "ledger",
    "dashboard": "audit",
    "settings": "users",
}


def fmt(x):
    if x is None:
        return "–"
    return f"{float(x):,.2f}".replace(",", "’")


templates.env.filters["money"] = fmt


@router.get("/")
def index():
    return RedirectResponse("/dashboard")


@router.get("/login")
def login(request: Request):
    with engine().begin() as c:
        first = not one(c, "select 1 from users")
    return templates.TemplateResponse(
        request, "auth/login.html", dict(first=first, allowed=local_setup(request))
    )


@router.get("/{page}")
@router.get("/{page}/{item}")
def view(request: Request, page: str, item: str = ""):
    require(page in pages, "Seite fehlt", 404)
    try:
        u, ctl = context(request)
    except Problem:
        return RedirectResponse("/login")
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        path = mapping.get(page, page)
        if path == "users" and u["role"] != "owner":
            rows = []
        else:
            if path == "users":
                with engine().begin() as identities:
                    rows = query(identities, a, path, request)
            else:
                rows = query(c, a, path + ("/" + item if item else ""), request)
        if item:
            rows = [rows]
        if page == "sources":
            for source in rows:
                source["fetch"] = doc(c, a, "fetch", source["id"])
                from datetime import datetime

                fetched = (source["fetch"] or {}).get("body", {})
                success = fetched.get("success")
                source["stale"] = source["state"] == "ACTIVE" and (
                    not success
                    or (now() - datetime.fromisoformat(success)).total_seconds()
                    > source["body"]["interval"] * 2
                )
                fetched.pop("processed", None)
        if page == "orders":
            for order in rows:
                order["wait_ms"] = (
                    (order["sent"] - order["created"]).total_seconds() * 1000 if order["sent"] else None
                )
                order["trades"] = allrows(c, "select * from fills where oid=:i", i=order["id"])
                for trade in order["trades"]:
                    from decimal import Decimal

                    trade["slippage_usdt"] = (trade["price"] - Decimal(order["plan"]["reference"])) * (
                        1 if order["side"] == "BUY" else -1
                    )
        s = snapshot(c, a)
        from app.modules.portfolio.analytics import chf, compare
        from app.modules.portfolio.report import report
        from app.modules.research.quality import report as quality_report
        from app.modules.research.research import CATEGORIES

        quality = quality_report(c, a) if page == "intelligence" else None
        conversion = chf(c, a, s["equity"])
        comparison = compare(c, a, item) if page == "orders" and item else {}
        costs = report(c, a) if page in ("performance", "portfolio") else {}
        from app.modules.operations.operations import metrics

        readings = metrics(c, a) if page == "operations" else []
        latest = doc(c, a, "performance", "last")
        issues = allrows(
            c, "select id,body from docs where kind='alerts' and state='OPEN' and aid=:a", a=a["id"]
        )
        assets = allrows(c, "select * from quotes_current order by symbol")
        curve = allrows(
            c,
            "select body->'after' as v from events where aid=:a and kind='performance.changed' order by seq desc limit 90",
            a=a["id"],
        )
        curve = [float(x["v"]["equity"]) for x in reversed(curve) if x["v"].get("equity") is not None]
        lower = min(curve, default=0)
        height = max(curve, default=0) - lower or 1
        points = " ".join(
            f"{i * 600 / max(1, len(curve) - 1):.1f},{125 - 105 * (v - lower) / height:.1f}"
            for i, v in enumerate(curve)
        )
        details = (
            allrows(
                c,
                "select * from events where aid=:a and (ref=:i or trace=:i or body::text like :pattern) order by seq desc limit 50",
                a=a["id"],
                i=item,
                pattern="%" + item + "%",
            )
            if item
            else []
        )
        groups = allrows(c, "select id,body from docs where aid=:a and kind='risk-groups'", a=a["id"])
    errors = []
    standby = {}
    if page == "settings":
        with engine("LIVE").begin() as c:
            real = account(c, False)
            errors = checks(real, now())
            if real["policy"] and a["mode"] != "LIVE":
                standby = dict(
                    id=real["id"],
                    state=real["state"],
                    reason=real["reason"],
                    sync=real["sync"],
                    orders=[
                        dict(
                            id=o["id"],
                            symbol=o["symbol"],
                            state=o["state"],
                            side=o["side"],
                            rest=o["qty"] - o["filled"],
                        )
                        for o in snapshot(c, real)["orders"]
                    ],
                )
    return templates.TemplateResponse(
        request,
        f"{page}/index.html",
        dict(
            categories=CATEGORIES,
            pages=pages,
            page=page,
            rows=rows,
            item=item,
            details=details,
            groups=groups,
            s=s,
            quality=quality,
            costs=costs,
            conversion=conversion,
            comparison=comparison,
            readings=readings,
            a=a,
            u=u,
            ctl=ctl,
            issues=issues,
            markets=assets,
            errors=errors,
            standby=standby,
            strategies=TEMPLATES,
            points=points,
            metrics=latest["body"] if latest else {},
            dump=lambda x: json.dumps(x, default=str, ensure_ascii=False, indent=2),
            age=lambda t: int((now() - t).total_seconds()) if t else None,
        ),
    )
