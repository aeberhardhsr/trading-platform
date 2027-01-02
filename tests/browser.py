import json
import secrets
import subprocess
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pyotp
import zxingcpp
from PIL import Image
from playwright.sync_api import sync_playwright

folder = Path(".secrets/tpe2e29")
credentials = folder / "browser"
url = "http://127.0.0.1:18444"
out = Path("test-results")
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    context = browser.new_context(viewport=dict(width=1440, height=960))
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response",
        lambda r: errors.append((r.status, r.url)) if r.status >= 400 and r.status != 409 else None,
    )
    page.on(
        "requestfailed",
        lambda r: (
            errors.append(r.url)
            if r.resource_type != "eventsource" and "ERR_ABORTED" not in str(r.failure)
            else None
        ),
    )
    page.set_default_timeout(7000)

    def age_test_mfa():
        # Only the dedicated offline browser fixture may simulate elapsed time.
        subprocess.run(
            [
                "docker",
                "compose",
                "-p",
                "tpe2e29",
                "exec",
                "-T",
                "db",
                "psql",
                "-U",
                "postgres",
                "-d",
                "testnet",
                "-v",
                "ON_ERROR_STOP=1",
                "-c",
                "update sessions set mfa_at=now()-interval '6 minutes' where name='Browser'; update users set last_step=last_step-12 where name='Browser'",
            ],
            check=True,
            capture_output=True,
        )

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    def goto(path):
        resp = page.goto(url + "/" + path)
        assert resp.ok, (path, resp.status)

    def fill(name, v):
        page.locator(f'[name="{name}"]:visible').first.fill(v)

    subprocess.run(
        [
            "docker",
            "compose",
            "-p",
            "tpe2e29",
            "run",
            "--no-deps",
            "--rm",
            "-e",
            "ISOLATED=1",
            "migrate",
            "python",
            "-m",
            "tests.browser_data",
        ],
        check=True,
    )
    goto("login")
    assert page.locator("link[rel=icon]").get_attribute("href") == "/static/favicon.svg"
    first = page.locator("[data-op=setup]").count()
    if first:
        fill("name", "Browser")
        password = secrets.token_hex(20)
        click("QR-Code anzeigen")
        qr = page.locator("#qr")
        qr.wait_for(state="visible")
        png = b64decode(qr.get_attribute("src").split(",", 1)[1])
        uri = urlsplit(zxingcpp.read_barcode(Image.open(BytesIO(png)).convert("RGB")).text)
        assert (
            uri.scheme == "otpauth" and uri.netloc == "totp" and parse_qs(uri.query)["issuer"] == ["Alpina"]
        )
        seed = parse_qs(uri.query)["secret"][0]
        assert seed == page.locator("#key").text_content()
        credentials.write_text(json.dumps([password, seed]))
    else:
        age_test_mfa()
        password, seed = json.loads(credentials.read_text())
        fill("name", "Browser")
    fill("password", password)
    fill("otp", pyotp.TOTP(seed).now())
    click("Konto einrichten" if first else "Anmelden")
    if first:
        page.locator("#continue").click()
    page.wait_for_url("**/dashboard")
    page.locator(".run-card .count").click()
    page.wait_for_url("**/intelligence?tab=model-runs&*")
    assert page.locator("tbody tr").count() == 2
    page.locator("[name=status]").select_option("Test")
    page.wait_for_url("**/intelligence?*status=Test*")
    assert {"from", "to"} <= parse_qs(urlsplit(page.url).query).keys()
    page.locator(".run-result summary").click()
    assert "Artikel 1" in page.locator(".run-result").inner_text()
    page.screenshot(path=out / "model-runs.png")
    goto("dashboard")
    sections = page.locator("#sidebar-navigation details[open]")
    assert sections.count() == 1 and "Handel" in sections.text_content()
    page.locator(".sidebar-section-summary").last.click()
    assert sections.count() == 2
    click("Seitenleiste einklappen")
    assert page.locator(".sidebar-link-icon:visible").count() > 0
    click("Seitenleiste ausklappen")
    goto("settings?tab=connections")
    assert page.locator("details[open] .sidebar-link-active").count() == 1
    assert page.locator(".tabs a").count() == 6
    click("Benutzermenü öffnen")
    page.locator("[data-theme-choice=dark]").click()
    page.reload()
    assert page.locator("html").get_attribute("data-theme") == "dark"
    assert page.locator("[name=json]").count() == 0
    page.locator("[data-open=connect-testnet]").click()
    assert page.locator("dialog[open] [type=password]").count() == 2
    page.keyboard.press("Escape")
    page.locator("[data-open=connect-ollama]").click()
    ollama = page.locator("#connect-ollama")
    assert ollama.locator("[name=port]").input_value() == "11434"
    assert ollama.locator("[data-ollama-url]").inner_text() == "http://host.docker.internal:11434/api/tags"
    fill("host", "modelle.lan")
    ollama.locator("[name=scheme]").select_option("https")
    fill("port", "8443")
    fill("api_path", "/ollama/api")
    assert ollama.locator("[data-ollama-url]").inner_text() == "https://modelle.lan:8443/ollama/api/tags"
    assert ollama.locator("[name=token]").input_value() == ""
    page.screenshot(path=out / "ollama.png")
    proxy_key = secrets.token_hex(16)
    fill("token", proxy_key)
    with page.expect_navigation():
        click("Bestätigen")
    assert proxy_key not in page.content()
    page.locator("[data-open=connect-ollama]").click()
    assert ollama.locator("[name=host]").input_value() == "modelle.lan"
    assert ollama.locator("[name=token]").input_value() == ""
    assert ollama.locator("[name=clear_token]").is_visible()
    assert ollama.locator("[data-ollama-url]").inner_text() == "https://modelle.lan:8443/ollama/api/tags"
    page.keyboard.press("Escape")
    page.locator('[data-check="ollama"]').click()
    page.get_by_text("Isolierter Testbetrieb", exact=False).wait_for(timeout=30000)
    page.locator(".integration").filter(has=ollama).get_by_role("button", name="Entfernen").click()
    with page.expect_navigation():
        click("Bestätigen")
    page.locator("[data-open=connect-openai]").click()
    test_key = secrets.token_hex(16)
    fill("token", test_key)
    age_test_mfa()
    with page.expect_response(
        lambda r: r.url.endswith("/settings/connections") and r.status == 403
    ) as denied:
        click("Bestätigen")
    assert denied.value.json()["code"] == "MFA_REQUIRED"
    errors.remove((403, denied.value.url))
    step = page.locator("#reauth[open]")
    step.wait_for()
    page.keyboard.press("Escape")
    assert page.locator("#connect-openai [name=token]").input_value() == test_key
    with page.expect_response(
        lambda r: r.url.endswith("/settings/connections") and r.status == 403
    ) as denied:
        page.locator("#connect-openai .primary").click()
    errors.remove((403, denied.value.url))
    step.wait_for()
    step.locator("[name=otp]").fill(pyotp.TOTP(seed).now())
    with page.expect_navigation():
        step.locator(".primary").click()
    toast = page.locator(".toast")
    toast.locator(".toast-message").filter(has_text="Verbindung gespeichert").wait_for()
    assert toast.locator(".toast-title").inner_text() == "Erfolgreich gespeichert"
    assert toast.locator(".toast-icon").inner_text() == "✓"
    assert toast.bounding_box()["width"] == 416
    page.wait_for_timeout(250)
    page.screenshot(path=out / "toast.png")
    page.wait_for_timeout(1000)
    assert toast.is_visible()
    toast.wait_for(state="detached", timeout=1800)
    assert test_key not in page.content()
    page.locator('[data-check="openai"]').click()
    page.get_by_text("Isolierter Testbetrieb", exact=False).wait_for(timeout=30000)
    assert test_key not in page.content()
    page.locator(".integration").filter(has=page.locator("#connect-openai")).get_by_role(
        "button", name="Entfernen"
    ).click()
    with page.expect_navigation():
        click("Bestätigen")
    toast.filter(has_text="Verbindung entfernt").wait_for()
    goto("settings")
    assert page.get_by_role("switch").get_attribute("aria-checked") == "false"
    goto("settings?tab=timezone")
    page.locator("[name=timezone]").select_option("Europe/Zurich")
    with page.expect_navigation():
        click("Zeitzone speichern")
    assert page.locator("body").get_attribute("data-timezone") == "Europe/Zurich"
    assert page.evaluate("deskTime.utc('2026-07-01T12:00')") == "2026-07-01T10:00:00.000Z"
    assert page.evaluate("deskTime.utc('2026-01-01T12:00')") == "2026-01-01T11:00:00.000Z"
    goto("dashboard")
    chart = page.locator(".line-art")
    chart.hover(position=dict(x=2, y=50))
    chart.locator(".cursor-line").wait_for()
    assert "9’876.00 USDT" in chart.locator(".chart-tip").inner_text()
    page.evaluate(
        "document.querySelector('main').replaceWith(document.querySelector('main').cloneNode(true))"
    )
    chart.hover(position=dict(x=chart.bounding_box()["width"] - 1, y=70))
    assert "10’000.00 USDT" in chart.locator(".chart-tip").inner_text()
    chart.press("End")
    assert "10’000.00 USDT" in chart.locator(".chart-tip").inner_text()
    chart.press("Home")
    chart.press("ArrowRight")
    assert "10’200.00 USDT" in chart.locator(".chart-tip").inner_text()
    page.screenshot(path=out / "chart.png")
    page.mouse.move(1, 1)
    chart.locator(".cursor-line").wait_for(state="hidden")
    page.set_viewport_size(dict(width=2300, height=1080))
    goto("models")
    assert page.url.endswith("/settings?tab=models")
    assert page.locator("main").bounding_box()["width"] > 2000
    click("+ Modell erstellen")
    fill("name", "Lokales Modell")
    fill("model", "Beispiel")
    with page.expect_navigation():
        click("Bestätigen")
    toast.filter(has_text="Eintrag erstellt").wait_for()
    row = page.locator("tr").filter(has_text="Lokales Modell").first
    row.locator(".row-toggle").click()
    click("Ändern")
    assert page.locator("dialog[open] [name=model]").input_value() == "Beispiel"
    fill("name", "Modell aktualisiert")
    with page.expect_navigation():
        click("Bestätigen")
    toast.filter(has_text="Änderungen gespeichert").wait_for()
    page.get_by_text("Modell aktualisiert", exact=True).first.wait_for()
    page.locator("[type=search]").fill("Modell aktualisiert")
    page.wait_for_url("**/settings?tab=models&q=*")
    assert page.locator("tbody tr").count() == 1
    assert "Noch kein Test" in page.locator("tbody").inner_text()
    goto("reconciliation")
    assert page.locator("[data-list=reconciliation] .difference").inner_text() == "-1"
    page.locator(".coverage [name=status]").select_option("BTCUSDT")
    page.locator(".coverage .pager").filter(has_text="1–1 von 1").wait_for()
    page.locator(".protection-history .pager").filter(has_text="1–1 von 1").wait_for()
    assert "Schutzprüfungen" not in page.locator(".coverage").inner_text()
    assert "Nach Kauf" in page.locator(".protection-history").inner_text()
    page.screenshot(path=out / "reconciliation.png", full_page=True)
    goto("audit")
    page.locator("[name=size]").select_option("10")
    page.wait_for_url("**/audit?*size=10*")
    click("Weiter")
    page.wait_for_url("**/audit?*page=2")
    page.locator("[type=search]").fill("nichtvorhanden1234")
    page.get_by_text("0–0 von 0").wait_for()
    page.locator("[type=search]").fill("")
    page.get_by_text("0–0 von 0").wait_for(state="hidden")
    assert "q=" not in page.url
    goto("operations")
    grid = page.locator("[data-grid=local]")
    grid.locator("[type=search]").fill("nichtvorhanden1234")
    grid.get_by_text("0–0 von 0").wait_for()
    grid.locator("[type=search]").fill("")
    grid.locator("tbody tr:visible").first.wait_for()
    goto("bots")
    page.locator(".row-toggle").first.click()
    click("Details")
    page.locator("#details dl").first.wait_for()
    toast.filter(has_text="Details geladen").wait_for()
    page.keyboard.press("Escape")
    page.screenshot(path=out / "bots-dark.png")
    page.locator(".row-toggle").first.click()
    click("Verlauf")
    page.locator("#details dl").first.wait_for()
    page.keyboard.press("Escape")
    goto("risk-groups")
    click("+ Neuer Eintrag")
    fill("name", "Testgruppe")
    for key, value in dict(
        weight="0",
        limit="0",
        positions="1",
        asset="100",
        risk="10",
        loss="10",
        drawdown="0.05",
        turnover="500",
        cooldown="60",
    ).items():
        fill(key, value)
    click("+ Hinzufügen")
    fill("value", "0.6")
    with page.expect_navigation(timeout=7000):
        click("Bestätigen")
    row = page.locator("tr").filter(has_text="Testgruppe").first
    row.locator(".row-toggle").click()
    click("Ändern")
    assert page.locator("dialog[open] [name=value]").input_value() == "0.6"
    page.keyboard.press("Escape")
    goto("research")
    click("+ Neuer Eintrag")
    fill("name", "Testlauf")
    for key in ("assumption", "success", "abort", "dataset"):
        fill(key, "Versuch")
    page.locator("[data-collection=variants] [data-add]").click()
    assert page.locator("dialog[open] [name=fast]").count() == 2
    page.locator("[data-collection=variants] [data-drop]").last.click()
    with page.expect_navigation(timeout=7000):
        click("Bestätigen")
    page.get_by_text("Testlauf", exact=True).first.wait_for()
    click("Benutzermenü öffnen")
    page.locator("[data-theme-choice=light]").click()
    for width in (1440, 360):
        page.set_viewport_size(dict(width=width, height=960))
        goto("dashboard")
        page.screenshot(path=out / f"desk-{width}.png")
        activity = page.locator(".bot-activity")
        assert "Kontodifferenz" in activity.inner_text() and "BUY" in activity.inner_text()
        assert activity.locator("a[href^='/orders/']").count() == 1
        activity.screenshot(path=out / f"activity-{width}.png")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if width == 360:
            click("Menü")
        pages = page.locator("#sidebar-navigation a").evaluate_all("els=>els.map(e=>e.getAttribute('href'))")
        assert "/models" not in pages and len(pages) == 20
        for path in (
            pages
            + ["/intelligence?tab=model-runs"]
            + ["/settings?tab=" + t for t in ("security", "models", "emergency", "timezone", "connections")]
        ):
            goto(path[1:])
            assert page.locator("h1").count() == 1, path
            assert page.locator("table").count() == page.locator(".list-toolbar").count(), path
            assert not page.locator("[name=json],[data-reset]").count(), path
            assert page.evaluate("document.documentElement.scrollWidth") <= width, (path, width)
            if width == 360:
                for table in page.locator("table[data-stack]").all():
                    assert table.evaluate("t => t.scrollWidth <= t.parentElement.clientWidth"), path
            if path == "/settings?tab=models":
                page.screenshot(path=out / f"models-{width}.png")
        page.screenshot(path=out / f"settings-{width}.png")
        goto("settings?tab=security")
        assert "Zugang und Sicherheit" not in page.locator("main").inner_text()
        page.locator(".row-toggle").first.click()
        assert page.locator(".action-menu:popover-open .list-icon").count() >= 2
        page.screenshot(path=out / f"actions-{width}.png")
        click("MFA erneuern")
        page.locator("#device[open]").wait_for()
        page.keyboard.press("Escape")
        goto("settings")
        click("Benutzermenü öffnen")
        assert not page.locator("#user-menu [data-open=reauth]").count()
        assert page.locator("#user-menu").is_visible()
        page.screenshot(path=out / f"account-{width}.png")
        page.keyboard.press("Escape")
        for target in ("LIVE", "TESTNET"):
            page.get_by_role("switch").click()
            with page.expect_navigation():
                click("Bestätigen")
            assert page.locator("header .badge").inner_text() == target
            assert page.locator(".state").inner_text() != "READY"
        goto("bots")
        click("+ Bot erstellen")
        close = page.locator("dialog[open] .modal-close")
        box = close.bounding_box()
        svg = close.locator("svg").bounding_box()
        for axis, size in [("x", "width"), ("y", "height")]:
            assert abs(box[axis] + box[size] / 2 - svg[axis] - svg[size] / 2) < 1
        assert page.locator("dialog[open] .field-section").count() >= 3
        page.screenshot(path=out / f"modal-{width}.png")
        close.click()
        click("+ Bot erstellen")
        page.keyboard.press("Escape")
        assert not page.locator("dialog[open]").count()
        click("+ Bot erstellen")
        name = "Prüfung " + secrets.token_hex(3)
        fill("name", name)
        frame = page.locator("dialog[open] select[name=frame]")
        assert frame.input_value() == "15m" and frame.locator("option").count() == 16
        frame.select_option("1M" if width == 360 else "1m")
        with page.expect_navigation():
            click("Bestätigen")
        page.get_by_text(name, exact=False).first.wait_for()
    page.route("**/api/v1/stream", lambda route: route.abort(), times=1)
    goto("orders")
    page.locator("#connection").wait_for(state="visible")
    # Reconnection must replace a stale snapshot, even after a dialog temporarily delays rendering.
    page.evaluate("document.querySelector('h1').textContent = 'alt'")
    page.locator("#connection").wait_for(state="hidden", timeout=15000)
    page.locator("h1").filter(has_text="Aufträge").wait_for()
    assert page.get_by_text("PARTIAL", exact=True).count() >= 1
    click("Bestand abbauen")
    position = page.locator("#reduce fieldset").first
    position.locator("[name=qty]").fill("0.0001")
    position.locator("[name=floor]").fill("99990")
    click("Auswirkungen prüfen")
    page.locator("#reduce pre").filter(has_text="Rest bei Vollausführung").wait_for()
    page.keyboard.press("Escape")
    goto("news")
    assert page.locator("tbody tr").count() == 2
    with page.expect_navigation():
        click("■ Not-Aus")
    assert page.locator(".state").inner_text() == "BLOCKED"
    goto("settings?tab=emergency")
    click("Wiederanlauf")
    fill("reason", "Test abgeschlossen")
    with page.expect_response(lambda r: r.url.endswith("/safety/resume")) as denied:
        click("Bestätigen")
    assert denied.value.status == 409
    page.keyboard.press("Escape")
    goto("settings?tab=security")
    age_test_mfa()
    page.locator(".row-toggle").first.click()
    click("MFA erneuern")
    fill("password", password)
    fill("otp", pyotp.TOTP(seed).now())
    click("QR-Code anzeigen")
    new_device = page.locator("[data-new-device]")
    new_device.wait_for()
    next_seed = new_device.locator("code").text_content()
    assert next_seed and next_seed != seed
    new_device.locator("[name=otp]").fill(pyotp.TOTP(next_seed).now())
    click("Gerät wechseln")
    page.locator("#recovery-code[open]").wait_for()
    credentials.write_text(json.dumps([password, next_seed]))
    assert page.locator("[data-recovery]").text_content()
    assert next_seed not in page.content()
    with page.expect_navigation():
        page.locator("#recovery-code .modal-close").click()
    assert page.url.endswith("settings?tab=security")
    # The first tab still has an open EventSource when another tab logs out.
    with page.expect_response(
        lambda response: response.url.endswith("/api/v1/stream") and response.status == 200
    ):
        goto("dashboard")
    second = page.context.new_page()
    second.goto(url + "/dashboard")
    second.get_by_role("button", name="Benutzermenü öffnen").click()
    second.get_by_role("menuitem", name="Logout").click()
    second.wait_for_url("**/login")
    page.wait_for_url("**/login", timeout=12000)
    browser.close()
    assert not errors, errors
    (out / "results.json").write_text(
        json.dumps(
            dict(
                widths=[360, 1440],
                widescreen=2300,
                theme_switch=True,
                connection_cycle=True,
                isolated_connection_check=True,
                ollama_connection=True,
                chart_cursor=True,
                settings_tabs=["mode", "timezone", "connections", "models", "security", "emergency"],
                modal_close_centered=True,
                mfa_step_up=True,
                device_change=True,
                crud_toasts=True,
                session_expiry_stream=True,
                structured_forms=True,
                pages=pages,
                errors=errors,
            ),
            indent=2,
        )
        + "\n",
        "utf8",
    )
    print("Browser OK · 360 / 1440 ·", len(pages), "Seiten")
