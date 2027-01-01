import json
import math
from datetime import timedelta
from decimal import Decimal as D
from types import SimpleNamespace

from playwright.sync_api import sync_playwright
from test_paper_sandbox import A, transaction, verify
from test_paper_sandbox import pytestmark as pytestmark
from test_paper_sandbox import sandbox as sandbox

from app.core.db import now, sql
from app.modules.portfolio.cockpit import allocation, chart, overview
from app.web.routers.pages import pages, sections, templates


def test_chart_is_time_scaled_and_preserves_missing_valuations():
    stamp = now()
    flat = chart([(stamp, D(2)), (stamp + timedelta(hours=1), D(2)), (stamp + timedelta(hours=4), D(2))])
    assert flat["points"] == "0.00,125.00 250.00,125.00 1000.00,125.00"
    assert chart([(stamp, D(1))]) is None
    assert allocation(dict(missing=["BTC"], equity=None), {}) == []


def test_dashboard_history_and_offline_render(sandbox):
    verify()
    at = now()
    metrics = dict(day=str(at.date()), base="10", loss="0", maximum="0.031")
    s = dict(
        equity=D(12458),
        cash=D(7458),
        flows=D(12000),
        invested=D(5000),
        net=D(458),
        positions=[dict(asset="BTC", qty=D("0.05"))],
        missing=[],
        budget=8000,
        available=2900,
        reserve=1000,
        reserved=100,
    )
    assets = [
        dict(symbol=symbol, body=dict(bid=price, ask=price + 1, status="TRADING"), gap=False, seen=at)
        for symbol, price in (("BTCUSDT", 100000), ("ETHUSDT", 3000))
    ]
    a = dict(A, policy=dict(max_age=60), state="READY", sync=at)
    with transaction(sandbox) as c:
        c.query("create temp table ticks (like public.ticks including defaults) on commit drop")
        sql(
            c,
            """insert into events(aid,kind,created,seq,body)
            select 'a','performance.changed',cast(:at as timestamptz)-interval '1 second'*(2001-i),i,
            jsonb_build_object('after',jsonb_build_object('equity',case when i=91 then 11900
            else 12000+0.225*i+32*sin(i/77.) end,'net',0.225*i))
            from generate_series(1,2000) i""",
            at=at,
        )
        sql(
            c,
            """insert into events(aid,kind,created,seq,body)
            values ('b','performance.changed',:at,3000,jsonb_build_object('after',jsonb_build_object('equity',50000)))""",
            at=at,
        )
        sql(
            c,
            """insert into ticks(aid,symbol,stamp,frame,revision,body)
            select 'a','BTCUSDT',cast(:at as timestamptz)-interval '1 hour'*i,'1h',1,
                jsonb_build_object('close',100000-i*100,'closed',true) from generate_series(1,25) i""",
            at=at,
        )
        d = overview(c, a, s, assets, metrics, {})
        assert d["curve"]["low"] == 11900 and d["curve"]["high"] < 13000
        assert len(d["curve"]["points"].split()) < 500
        assert d["today"] == 448 and d["markets"][0]["delta"] > 0
        assert math.isclose(sum(r["pct"] for r in d["allocation"]), 100)
        assert d["markets"][1]["delta"] is None
        net = overview(c, a, s, assets, metrics, {"curve": "net", "span": "all"})
        assert net["curve"]["last"] == 458 and net["curve"]["low"] < 1
    html = templates.env.get_template("dashboard/index.html").render(
        s=s,
        cockpit=d,
        dump=json.dumps,
        labels={},
        page="dashboard",
        pages=pages,
        sections=sections,
        a=a,
        metrics=metrics,
        issues=[],
        markets=assets,
        age=lambda stamp: 1,
        rows=[],
        listing=dict(page=1, pages=1, options={}),
        ctl=dict(generation=1),
        u=dict(name="Mock", role="owner"),
        initials="M",
        request=SimpleNamespace(query_params={}),
    )
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(offline=True)
        page.set_default_timeout(4000)
        page.route(
            "https://tpfix011sandbox.invalid/",
            lambda route: route.fulfill(content_type="text/html; charset=utf-8", body=html),
        )
        page.goto("https://tpfix011sandbox.invalid/")
        for name in ("site", "cockpit"):
            page.add_style_tag(path=f"app/static/css/{name}.css")
        page.add_script_tag(path="app/static/js/lists.js")
        page.evaluate("lists.init()")
        for width in (1440, 1024, 360):
            page.set_viewport_size(dict(width=width, height=940))
            page.evaluate(
                "v => document.documentElement.dataset.theme=v", "dark" if width == 1024 else "light"
            )
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
            assert page.locator(".line-art svg").is_visible()
            assert not page.locator(".line-art a, a .line-art").count()
        page.locator(".cockpit input[type=search]").fill("ETH")
        page.wait_for_function("document.querySelectorAll('.watch tbody tr:not([hidden])').length===1")
        assert "ETHUSDT" in page.locator(".watch tbody tr:visible").inner_text()
        browser.close()
