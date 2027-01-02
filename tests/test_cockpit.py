import json
import re
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D
from html import unescape

from test_api import api as api

from app.core.db import engine, put, sql, uid
from app.modules.portfolio.cockpit import allocation, chart
from app.web.timezones import local_time


def test_chart():
    stamp = datetime(2026, 3, 29, 0, tzinfo=timezone.utc)
    flat = chart(
        [(stamp, D(2)), (stamp + timedelta(hours=1), D(2)), (stamp + timedelta(hours=4), D(2))],
        "Europe/Zurich",
    )
    assert flat["points"] == "0.00,125.00 250.00,125.00 1000.00,125.00"
    assert flat["labels"] == ["01:00", "03:00", "04:00", "05:00", "06:00"]
    assert json.loads(json.dumps(flat["samples"]))[1] == [250, 125, "2026-03-29T01:00:00+00:00", "2"]
    assert chart([(stamp, D(1))]) is None
    assert allocation(dict(missing=["BTC"], equity=None), {}) == []
    assert local_time("2026-12-31T23:30:00+00:00", "Europe/Zurich") == "01.01.2027 00:30:00"


def test_dashboard_links_to_counted_runs(api, db, monkeypatch):
    end = datetime(2026, 7, 1, 12, tzinfo=timezone.utc)
    monkeypatch.setattr("app.modules.portfolio.cockpit.now", lambda: end)
    with engine().begin() as c:
        for name, age in [("Alt", 31), ("Grenze", 30), ("Testlauf", 2), ("Später", 0)]:
            put(
                c,
                db,
                "model-runs",
                name,
                dict(
                    test=name == "Testlauf",
                    profile=dict(body=dict(name="Profil", model="Beispiel", prompt="Interner Prompt")),
                    result=dict(summary="Ergebnis " + name, confidence=0, direction="UNKNOWN"),
                    validation="VALID",
                ),
            )
            sql(
                c,
                "update docs set created=:t where kind='model-runs' and id=:i",
                t=end - timedelta(days=age),
                i=name,
            )
    dashboard = api.get("/dashboard").text
    assert '<strong class="count">2</strong>' in dashboard
    url = unescape(re.search(r'href="(/intelligence\?tab=model-runs[^"]+)"', dashboard)[1])
    page = api.get(url).text
    assert "1–2 von 2" in page and "Ergebnis Grenze" in page and "Ergebnis Testlauf" in page
    assert "Ergebnis Alt" not in page and "Ergebnis Später" not in page and "Interner Prompt" not in page
    assert "Manuell klassifizierte Stichprobe" not in page
    assert "Manuell klassifizierte Stichprobe" in api.get("/intelligence").text
    fragment = api.get(url + "&status=Test&q=Profil", headers={"X-List-Only": "1"}).text
    assert "1–1 von 1" in fragment and "Ergebnis Testlauf" in fragment and "Ergebnis Grenze" not in fragment
    for key in ("tab", "from", "to"):
        assert f'type="hidden" name="{key}"' in fragment
    assert api.get("/intelligence?tab=model-runs&from=invalid").status_code == 422


def test_timezone(api, db):
    path = "/api/v1/settings/timezone"
    assert api.get("/api/v1/settings").json()["timezone"] == "UTC"
    assert api.post(path, json={"timezone": "Invalid/City"}).status_code == 422
    with engine().begin() as c:
        sql(c, "update ledger set created='2026-07-01 13:22:10+00'")
        sql(c, "insert into users(name,role,password,mfa) values('second','reader','!','!')")
        sql(
            c,
            """insert into events(aid,kind,created,body)
        select :a,'performance.changed',now()-interval '1 second'*(2001-i),
         jsonb_build_object('after',jsonb_build_object('equity',case when i=91 then 9000 else 10000+i end,'net',i))
         from generate_series(1,2000) i""",
            a=db["id"],
        )
    assert api.post(path, json={"timezone": "Europe/Zurich"}).status_code == 200
    assert "01.07.2026 15:22:10" in api.get("/ledger", headers={"X-List-Only": "1"}).text
    assert "13:22:10+00:00" in api.get("/api/v1/export").text
    for url in ["/dashboard", "/performance?curve=net"]:
        html = api.get(url).text
        assert "data-samples=" in html and 'data-timezone="Europe/Zurich"' in html
        samples = json.loads(unescape(re.search(r'data-samples="([^"]+)"', html)[1]))
        assert 2 < len(samples) < 500
        if url == "/dashboard":
            assert min(D(row[3]) for row in samples) == 9000
    assert (
        api.post(
            "/api/v1/settings/mode", json={"mode": "LIVE"}, headers={"Idempotency-Key": uid()}
        ).status_code
        == 200
    )
    assert api.get("/api/v1/settings").json()["timezone"] == "Europe/Zurich"
    with engine().begin() as c:
        assert sql(c, "select timezone from users where name='second'").scalar() == "UTC"
