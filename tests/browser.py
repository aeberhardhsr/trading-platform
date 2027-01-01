import json
import secrets
from base64 import b64decode
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import pyotp
import zxingcpp
from PIL import Image
from playwright.sync_api import sync_playwright

folder = Path(".secrets/tpe2e28")
credentials = folder / "browser"
url = "http://127.0.0.1:18444"
out = Path("test-results")
out.mkdir(exist_ok=True)
with sync_playwright() as pw:
    browser = pw.chromium.launch()
    page = browser.new_page(viewport=dict(width=1440, height=960))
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

    def click(label):
        page.get_by_role("button", name=label, exact=True).first.click()

    def goto(path):
        resp = page.goto(url + "/" + path)
        assert resp.ok, (path, resp.status)

    def fill(name, v):
        page.locator(f'[name="{name}"]:visible').first.fill(v)

    goto("login")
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
        password, seed = json.loads(credentials.read_text())
        fill("name", "Browser")
    fill("password", password)
    fill("otp", pyotp.TOTP(seed).now())
    click("Konto einrichten" if first else "Anmelden")
    if first:
        page.locator("#continue").click()
    page.wait_for_url("**/dashboard")
    goto("paper-trading")
    click("Neue Sitzung")
    with page.expect_navigation():
        click("Bestätigen")
    click("Demo laden")
    with page.expect_navigation():
        click("Bestätigen")
    page.wait_for_timeout(4500)
    goto("dashboard")
    assert "10’" in page.locator("main").inner_text(), page.locator("main").inner_text()[:400]
    for width in (1440, 360):
        page.set_viewport_size(dict(width=width, height=960))
        goto("dashboard")
        page.screenshot(path=out / f"desk-{width}.png")
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        if width == 360:
            click("Menü")
        pages = page.locator("nav a").evaluate_all("els=>els.map(e=>e.getAttribute('href'))")
        for path in pages:
            goto(path[1:])
            assert page.locator("h1").count() == 1, path
            assert page.evaluate("document.documentElement.scrollWidth") <= width, (path, width)
        page.screenshot(path=out / f"settings-{width}.png")
        page.get_by_role("switch").click()
        click("Bestätigen")
        page.locator("#message").filter(has_text="Freigabe fehlt").wait_for()
        assert page.locator("header .badge").inner_text() == "PAPER"
        goto("bots")
        click("+ Bot erstellen")
        page.keyboard.press("Escape")
        assert not page.locator("dialog[open]").count()
        click("+ Bot erstellen")
        name = "Prüfung " + secrets.token_hex(3)
        fill("name", name)
        with page.expect_navigation():
            click("Bestätigen")
        page.get_by_text(name, exact=False).first.wait_for()
    page.route("**/api/v1/stream", lambda route: route.abort(), times=1)
    goto("orders")
    page.locator("#connection").wait_for(state="visible")
    # Reconnection must replace a stale snapshot, even after a dialog temporarily delays rendering.
    page.evaluate("document.querySelector('h1').textContent = 'alt'")
    page.locator("#connection").wait_for(state="hidden", timeout=15000)
    page.wait_for_function("document.querySelector('h1').textContent !== 'alt'")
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
    assert page.locator(".state").inner_text() == "PAUSED"
    goto("settings")
    click("Wiederanlauf")
    fill("reason", "Test abgeschlossen")
    with page.expect_navigation():
        click("Bestätigen")
    assert page.locator(".state").inner_text() == "READY"
    browser.close()
    assert not errors, errors
    (out / "results.json").write_text(
        json.dumps(dict(widths=[360, 1440], pages=pages, errors=errors), indent=2) + "\n", "utf8"
    )
    print("Browser OK · 360 / 1440 ·", len(pages), "Seiten")
