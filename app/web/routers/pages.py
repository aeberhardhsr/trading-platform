import json
from decimal import Decimal

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import APP_DIR, local_setup
from app.core.db import Problem, account, allrows, doc, engine, now, one, require
from app.core.domain import TEMPLATES
from app.integrations.connections import PROVIDERS, ollama_form, summary
from app.modules.operations.release import checks
from app.modules.trading.book import snapshot
from app.modules.trading.protection import protection_report
from app.web.forms import LABELS, MODELS, describe
from app.web.routers.api import context, query
from app.web.timezones import local_time, zones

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
    "approvals": "Freigaben",
    "orders": "Aufträge",
    "ledger": "Journal",
    "reconciliation": "Abgleich",
    "performance": "Performance",
    "alerts": "Alarme",
    "audit": "Audit",
    "operations": "Betrieb",
    "settings": "Einstellungen",
}
sections = {
    "Handel": [
        ("dashboard", "squares-2x2"),
        ("portfolio", "square-3-stack-3d"),
        ("bots", "cpu-chip"),
        ("master", "server"),
        ("risk-groups", "shield-check"),
        ("strategies", "bars-arrow-down"),
    ],
    "Labor": [
        ("sources", "circle-stack"),
        ("news", "list-bullet"),
        ("intelligence", "magnifying-glass"),
        ("research", "code-bracket"),
        ("backtesting", "clock"),
        ("approvals", "check"),
    ],
    "Finanzen": [
        ("orders", "arrow-right"),
        ("ledger", "list-bullet"),
        ("reconciliation", "arrow-path"),
        ("performance", "chart-bar"),
    ],
    "System": [
        ("alerts", "exclamation-triangle"),
        ("audit", "information-circle"),
        ("operations", "computer-desktop"),
        ("settings", "adjustments-horizontal"),
    ],
}

mapping = {
    "master": "targets",
    "intelligence": "events",
    "research": "hypotheses",
    "backtesting": "jobs",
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


def quantity(value):
    text = format(Decimal(value), "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def difference(actual, expected):
    delta = Decimal(str(actual)) - Decimal(str(expected))
    return ("+" if delta > 0 else "") + quantity(delta)


templates.env.filters["difference"] = difference
templates.env.filters["quantity"] = quantity
templates.env.filters["money"] = fmt
templates.env.filters["local_time"] = local_time


def model_tests(c, a, rows):
    tests = allrows(
        c,
        """select distinct on (j.body->>'id') j.body->>'id' as profile, j.status, j.created,
                  j.result#>'{body,profile,body}' = m.body as matches,
                  case when jsonb_typeof(j.result)='string' then j.result#>>'{}' end as reason,
                  h.body->>'reason' as failure
           from jobs j
           join docs m on m.aid=j.aid and m.kind='models' and m.id=j.body->>'id'
           left join docs h on h.aid=j.aid and h.kind='model-health' and h.id=m.id
           where j.aid=:a and j.task='model' and j.body->>'test'='true' and m.id=any(:ids)
           order by j.body->>'id', j.created desc, j.id desc""",
        a=a["id"],
        ids=[r["id"] for r in rows],
    )
    for test in tests:
        if test["reason"] == "Modell vorübergehend gesperrt" and test["failure"]:
            test["reason"] = test["failure"]
    return {t["profile"]: t for t in tests}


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
    if page == "models" and not item:
        from urllib.parse import urlencode

        return RedirectResponse(
            "/settings?"
            + urlencode({"tab": "models", **{k: v for k, v in request.query_params.items() if k != "tab"}}),
            status_code=308,
        )
    require(page in pages, "Seite fehlt", 404)
    try:
        u, ctl = context(request)
    except Problem as exc:
        if exc.status != 401:
            raise
        return RedirectResponse("/login")
    names = u["name"].replace(".", " ").split()
    initials = (names[0][0] + names[-1][0] if len(names) > 1 else u["name"][:2]).upper()
    tabs = {"mode": "Betriebsmodus", "timezone": "Zeitzone"}
    if u["role"] == "owner":
        tabs.update(connections="Verbindungen", models="Modelle")
    tabs["security"] = "Benutzer & Sicherheit" if u["role"] == "owner" else "Sicherheit"
    if u["role"] != "reader":
        tabs["emergency"] = "Notfall"
    tab = request.query_params.get("tab", "mode") if page == "settings" else None
    if page == "settings" and tab not in tabs:
        return RedirectResponse("/settings")
    if page == "intelligence" and request.query_params.get("tab") == "model-runs":
        tab = "model-runs"
    list_page = tab if tab in ("models", "model-runs") else page
    require(not item or page in ("bots", "orders"), "Seite fehlt", 404)
    listing: dict = {}
    connections = {}
    ollama = {}
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        path = mapping.get(list_page, list_page)
        if path == "users" and tab != "security":
            if u["role"] == "owner" and tab == "connections":
                with engine().begin() as identities:
                    connections = summary(identities)
                    ollama = ollama_form(identities)
            rows = []
        else:
            if path == "users":
                with engine().begin() as identities:
                    rows = query(
                        identities,
                        a,
                        path,
                        request,
                        listing,
                        own_user=None if u["role"] == "owner" else u["name"],
                    )
            else:
                rows = query(c, a, path + ("/" + item if item else ""), request, listing)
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
        from app.modules.research.research import CATEGORIES

        profiles = {}
        if page == "news":
            profiles = {
                row["id"]: row["name"]
                for row in allrows(
                    c,
                    """select id,body->>'name' as name from docs
                   where aid=:a and kind='models' and state='ACTIVE' order by name""",
                    a=a["id"],
                )
            }
        tests = model_tests(c, a, rows) if tab == "models" and rows else {}
        list_context = dict(
            model_tests=tests,
            profiles=profiles,
            page=list_page,
            rows=rows,
            item=item,
            listing=listing,
            categories=CATEGORIES,
            tab=tab,
            a=a,
            u=u,
            ctl=ctl,
            dump=lambda x: json.dumps(x, default=str, ensure_ascii=False),
        )
        if request.headers.get("X-List-Only") == "1" and not item and listing:
            return templates.TemplateResponse(request, "partials/table_fragment.html", list_context)
        s = snapshot(c, a)
        protection = protection_report(c, a, s) if page == "reconciliation" else None
        from app.modules.portfolio.analytics import chf, compare
        from app.modules.portfolio.report import report
        from app.modules.research.quality import report as quality_report

        quality = quality_report(c, a) if list_page == "intelligence" else None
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
        cockpit = None
        if page in ("dashboard", "performance"):
            from app.modules.portfolio.cockpit import bot_activity, overview

            cockpit = overview(
                c, a, s, assets, latest["body"] if latest else {}, request.query_params, u["timezone"]
            )
            if page == "dashboard":
                cockpit["bots"] = bot_activity(c, a, s, cockpit)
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
        bots = (
            allrows(c, "select id,body from docs where aid=:a and kind='bots'", a=a["id"])
            if page in ("approvals", "research", "backtesting", "reconciliation")
            else []
        )
    schema = describe(list_page, groups, bots) if list_page in MODELS else []
    errors = checks(a, now()) if tab == "mode" else []
    standby = {}
    if tab == "mode":
        with engine("LIVE").begin() as c:
            real = account(c, False)
            if real["policy"].get("fingerprint") and a["mode"] != "LIVE":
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
            tabs=tabs,
            zones=zones() if tab == "timezone" else (),
            initials=initials,
            profiles=profiles,
            bot_names={b["id"]: b["body"]["name"] for b in bots},
            model_tests=tests,
            sections=sections,
            schema=schema,
            labels=LABELS,
            listing=listing,
            tab=tab,
            providers=PROVIDERS,
            ollama=ollama,
            connections=connections,
            page=page,
            rows=rows,
            item=item,
            details=details,
            groups=groups,
            s=s,
            protection=protection,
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
            cockpit=cockpit,
            metrics=latest["body"] if latest else {},
            dump=lambda x: json.dumps(x, default=str, ensure_ascii=False, indent=2),
            age=lambda t: int((now() - t).total_seconds()) if t else None,
        ),
    )
