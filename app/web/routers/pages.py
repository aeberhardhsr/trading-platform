import json
import os

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.core.config import APP_DIR, local_setup
from app.core.db import Problem, account, allrows, doc, engine, now, one, require
from app.core.domain import TEMPLATES
from app.core.partition import release_key
from app.integrations.connections import PROVIDERS, ollama_form, summary
from app.modules.operations.release import checks
from app.modules.trading.book import snapshot
from app.web.forms import LABELS, MODELS, describe
from app.web.partition import verify_account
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
        ("paper-trading", "cube"),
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
    tabs = {"mode": "Betriebsmodus"}
    if u["role"] == "owner":
        tabs.update(connections="Verbindungen", models="Modelle")
    tabs["security"] = "Benutzer & Sicherheit" if u["role"] == "owner" else "Sicherheit"
    if u["role"] != "reader":
        tabs["emergency"] = "Notfall"
    tab = request.query_params.get("tab", "mode") if page == "settings" else None
    if page == "settings" and tab not in tabs:
        return RedirectResponse("/settings")
    list_page = "models" if tab == "models" else page
    require(not item or page in ("bots", "orders"), "Seite fehlt", 404)
    listing: dict = {}
    connections = {}
    ollama = {}
    pilot_accounts = {}
    with engine(ctl["mode"]).begin() as c:
        a = account(c, False)
        verify_account(request, ctl, c, a)
        path = mapping.get(list_page, list_page)
        if path == "users" and tab != "security":
            if u["role"] == "owner" and tab in ("mode", "connections"):
                with engine().begin() as identities:
                    connections = summary(identities)
                    if tab == "connections":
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
        from app.modules.research.paper_models import TASKS as paper_tasks
        from app.modules.research.research import CATEGORIES

        profiles = {}
        cloud_profiles = {}
        cloud_grants = []
        report_day = None
        input_kind = {
            "news": "news",
            "research": "hypotheses",
            "backtesting": "backtests",
            "performance": "reports",
        }.get(page)
        paper_owner = a["mode"] == "PAPER" and u["role"] == "owner"
        if paper_owner and tab == "models":
            from app.modules.research.paper_cloud import outstanding

            cloud_grants = outstanding(c, a, u)
        if page == "news" or (paper_owner and input_kind):
            for row in allrows(
                c,
                """select id, body->>'name' as name,body->>'task' as task,
                                    body->>'provider' as provider,body->'cloud' as cloud from docs
                                    where aid=:a and kind='models' and state='ACTIVE' order by name""",
                a=a["id"],
            ):
                if a["mode"] != "PAPER":
                    profiles[row["id"]] = row["name"]
                elif (
                    paper_owner
                    and row["task"] in paper_tasks
                    and paper_tasks[row["task"]][0] == input_kind
                    and (
                        input_kind == "news"
                        or row["provider"] == "Ollama"
                        or (row["provider"] == "OpenAI" and row["cloud"] is True)
                    )
                ):
                    profiles[row["id"]] = f"{row['task']} · {row['name']} ({row['provider']})"
                    if input_kind != "news" and row["provider"] == "OpenAI":
                        cloud_profiles[row["id"]] = profiles[row["id"]]
            if paper_owner and page == "performance":
                report_day = one(
                    c,
                    "select id from docs where aid=:a and kind='reports' and state='CLOSED' order by id desc limit 1",
                    a=a["id"],
                )
        list_context = dict(
            profiles=profiles,
            cloud_profiles=cloud_profiles,
            page=list_page,
            rows=rows,
            item=item,
            listing=listing,
            paper_release=release_key() if os.getenv("WEB_SCOPE") == "paper" else "",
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
        from app.modules.portfolio.analytics import chf, compare
        from app.modules.portfolio.report import report
        from app.modules.research.quality import report as quality_report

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
        bots = (
            allrows(c, "select id,body from docs where aid=:a and kind='bots'", a=a["id"])
            if page in ("approvals", "research", "backtesting")
            else []
        )
    schema_key = "pilot" if tab == "mode" else list_page
    schema = describe(schema_key, groups, bots) if schema_key in MODELS else []
    errors = []
    standby = {}
    if tab == "mode" and u["role"] == "owner":
        for mode in ("TESTNET", "LIVE"):
            with engine(mode).begin() as target:
                pilot_accounts[mode] = dict(
                    account=account(target, False)["id"],
                    fingerprint=connections.get(mode.lower(), {}).get("fingerprint") or "",
                )
    if tab == "mode":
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
            paper_release=release_key() if os.getenv("WEB_SCOPE") == "paper" else "",
            categories=CATEGORIES,
            pages=pages,
            tabs=tabs,
            initials=initials,
            profiles=profiles,
            cloud_profiles=cloud_profiles,
            cloud_grants=cloud_grants,
            report_day=report_day,
            bot_names={b["id"]: b["body"]["name"] for b in bots},
            sections=sections,
            schema=schema,
            labels=LABELS,
            listing=listing,
            tab=tab,
            providers=PROVIDERS,
            ollama=ollama,
            connections=connections,
            pilot_accounts=pilot_accounts,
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
