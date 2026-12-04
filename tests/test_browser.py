import os
import re
import socket
import threading
import time

import pytest
import uvicorn
from playwright.sync_api import expect, sync_playwright

from app.main import app


@pytest.fixture(scope="module")
def base_url():
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        host, port = listener.getsockname()
        server = uvicorn.Server(uvicorn.Config(app, log_level="error"))
        thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
        thread.start()
        try:
            deadline = time.monotonic() + 5
            while not server.started and thread.is_alive() and time.monotonic() < deadline:
                time.sleep(0.02)
            assert server.started
            yield f"http://{host}:{port}"
        finally:
            server.should_exit = True
            thread.join(timeout=5)


def test_mobile_review_edit_findings_letter_and_clear(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800}, is_mobile=True, has_touch=True)
        page.goto(base_url + "/classic")
        page.get_by_role("link", name="Try a sample bill").click()
        page.get_by_role("button", name="Use monthly pharmacy bill").click()
        expect(page.get_by_role("heading", name="Review bill lines")).to_be_focused()
        page.get_by_role("button", name="Check confirmed lines").click()
        expect(page.get_by_role("status")).to_contain_text("confirm every line")
        first = page.get_by_role("group", name="Line 1")
        checks = page.get_by_label("Confirm this line")
        for check in checks.all():
            check.check()
        first.get_by_label("Amount paid (₹)", exact=True).fill("119")
        expect(first.get_by_label("Confirm this line")).not_to_be_checked()
        first.get_by_label("Confirm this line").check()
        page.get_by_role("button", name="Check confirmed lines").click()
        expect(page.get_by_role("heading", name="Price findings")).to_be_visible()
        expect(page.get_by_text("Possible discrepancy · Line 1")).to_be_visible()
        expect(page.get_by_text("Illustrative savings", exact=False)).to_contain_text("₹59.00")
        page.get_by_role("button", name="Draft a clarification letter").click()
        letter = page.get_by_label("Editable clarification letter")
        expect(letter).to_have_value(re.compile("corrected bill and refund"))
        letter.fill("My edited letter")
        with page.expect_download() as info:
            page.get_by_role("button", name="Download letter").click()
        assert info.value.path().read_text(encoding="utf-8") == "My edited letter"
        page.get_by_role("button", name="Clear this bill").click()
        expect(letter).to_have_value("")
        expect(page.get_by_role("heading", name="Price findings")).to_be_hidden()
        expect(page.get_by_role("status")).to_contain_text("working copy was cleared")
        assert page.locator("body").evaluate("(body) => body.scrollWidth") == 360
        browser.close()


@pytest.mark.parametrize("width", [360, 768, 1440])
def test_prototype_bill_journey(base_url, width):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 800})
        page.goto(base_url)
        assert page.locator("#app").bounding_box()["width"] == min(width, 1200)
        assert page.evaluate("document.body.scrollWidth") == width
        page.goto(base_url)
        page.get_by_role("button", name="Try a sample").click()
        page.get_by_role("button", name=re.compile("Hospital bill")).click()
        expect(page.get_by_role("button", name=re.compile("lines ticked"))).to_be_disabled()
        unconfirmed = page.get_by_role("button", name=re.compile("^Confirm line "))
        for _ in range(unconfirmed.count()):
            unconfirmed.first.click()
        page.get_by_role("button", name="Check prices").click()
        page.get_by_role("button", name="Write letter").click()
        letter = page.get_by_label("Letter text")
        letter.fill("Please review this bill.")
        expect(letter).to_have_value("Please review this bill.")
        page.get_by_role("button", name="Clear bill", exact=True).click()
        page.get_by_role("dialog").get_by_role("button", name="Clear bill").click()
        expect(page.get_by_role("button", name="Try a sample")).to_be_visible()
        browser.close()


def test_upload_requires_image_and_never_substitutes_sample(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=capture")
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        expect(page.get_by_role("button", name="Preview exact image")).to_be_disabled()
        expect(page.get_by_label("Choose bill photo")).to_be_visible()
        assert page.evaluate("document.body.scrollWidth") == 360
        browser.close()


def test_mobile_camera_entry_uses_same_private_preview(base_url):
    import base64

    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=capture")
        camera = page.get_by_label("Take bill photo")
        expect(camera).to_have_attribute("capture", "environment")
        camera.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": image})
        expect(page.get_by_role("button", name="Preview exact image")).to_be_enabled()
        assert camera.input_value() == ""
        page.get_by_role("button", name="Preview exact image").click()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        assert page.evaluate("document.body.scrollWidth") == 360
        camera.set_input_files({"name": "bill.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4"})
        expect(page.get_by_role("status")).to_contain_text("Use Choose bill photo or PDF")
        expect(page.get_by_role("button", name="Preview exact image")).to_be_disabled()
        camera.set_input_files({"name": "bill.heic", "mimeType": "image/heic", "buffer": b"heic"})
        expect(page.get_by_role("status")).to_contain_text("not a supported still HEIC photo")
        browser.close()


@pytest.mark.parametrize("width", [360, 1440])
def test_redacted_upload_and_text_review(base_url, width):
    import base64

    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 900})
        sent = []

        def provider(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"text": "TEST ITEM 2 10.00 20.00", "requires_review": True})

        page.route("**/api/v1/extractions", provider)
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        consent = page.get_by_role("checkbox")
        expect(consent).to_be_disabled()
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        assert not sent
        page.evaluate("""() => {
          const create = URL.createObjectURL.bind(URL);
          URL.createObjectURL = blob => { window.previewBlob = blob; return create(blob); };
        }""")
        page.get_by_role("button", name="Preview exact image").click()
        preview = page.get_by_alt_text("Exact image to be sent for reading")
        expect(preview).to_be_visible()
        preview_bytes = page.evaluate(
            "async () => Array.from(new Uint8Array(await window.previewBlob.arrayBuffer()))"
        )
        expect(consent).to_be_enabled()
        consent.check()
        page.get_by_role("button", name="Read redacted bill").click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("TEST ITEM 2 10.00 20.00")
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 1", exact=True)
        expect(item.get_by_label("Quantity", exact=True)).to_have_value("2")
        check = page.get_by_role("button", name="Check confirmed items")
        expect(check).to_be_disabled()
        item.get_by_label("I checked this item against the photo").check()
        item.get_by_label("Amount", exact=True).fill("21.00")
        expect(check).to_be_disabled()
        item.get_by_label("I checked this item against the photo").check()
        check.click()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        expect(page.get_by_text("Difference: \u20b91.00", exact=False)).to_be_visible()
        assert page.evaluate("document.body.scrollWidth") == width
        item.get_by_label("Quantity", exact=True).fill("3")
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_have_count(0)
        expect(page.get_by_label("Application version")).to_contain_text("v0.2.50")
        assert sent[0]["consent"] is True
        assert sent[0]["image"].startswith("data:image/jpeg;base64,")
        assert bytes(preview_bytes) == base64.b64decode(sent[0]["image"].split(",", 1)[1])
        page.get_by_role("button", name="Back", exact=True).click()
        page.goto(base_url + "/?screen=capture")
        expect(consent).not_to_be_checked()
        expect(page.get_by_label("Extracted bill text")).to_have_count(0)
        browser.close()


@pytest.mark.parametrize("width", [360, 1440])
def test_real_bill_review_keeps_exact_sent_photo_and_item_crop(base_url, width):
    import base64

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 900})
        page.goto(base_url + "/?screen=capture")
        encoded = page.evaluate("""() => {
          const canvas = document.createElement('canvas'); canvas.width = 600; canvas.height = 400;
          const context = canvas.getContext('2d'); context.fillStyle = 'white';
          context.fillRect(0, 0, 600, 400); context.fillStyle = 'black';
          context.font = '28px sans-serif'; context.fillText('TEST ITEM 2 10.00 20.00', 30, 160);
          return canvas.toDataURL('image/png').split(',')[1];
        }""")
        sent = []

        def provider(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={
                "text": "TEST ITEM 2 10.00 20.00\nMYSTERY TABLET",
                "requires_review": True,
                "provider": "Groq",
            })

        page.route("**/api/v1/extractions", provider)
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": base64.b64decode(encoded)}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        photo = page.get_by_alt_text("Edited bill sent for reading")
        expect(photo).to_be_visible()
        assert sent[0]["image"].startswith("data:image/jpeg;base64,")
        assert photo.get_attribute("src").startswith("blob:")
        expect(photo).to_have_js_property("naturalWidth", 600)
        item = page.get_by_role("group", name="Item 1", exact=True)
        item.get_by_role("button", name="Select photo area for item 1").click()
        box = photo.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.05, box["y"] + box["height"] * 0.25)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.95, box["y"] + box["height"] * 0.55)
        page.mouse.up()
        crop = item.get_by_alt_text("Photo area for item 1")
        expect(crop).to_be_visible()
        assert crop.get_attribute("src").startswith("blob:")
        item.get_by_label("I checked this item against the photo").check()
        item.get_by_role("button", name="Select photo area for item 1").click()
        box = photo.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.1, box["y"] + box["height"] * 0.3)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.8, box["y"] + box["height"] * 0.5)
        page.mouse.up()
        expect(item.get_by_label("I checked this item against the photo")).not_to_be_checked()
        item.get_by_label("I checked this item against the photo").check()
        item.get_by_label("Description").fill("CORRECTED ITEM")
        expect(item.get_by_label("I checked this item against the photo")).not_to_be_checked()
        page.get_by_text("1 other OCR line to inspect").click()
        page.get_by_role("button", name="Add line 1 as item").click()
        added = page.get_by_role("group", name="Item 2", exact=True)
        expect(added.get_by_label("Description")).to_have_value("MYSTERY TABLET")
        expect(added.get_by_label("I checked this item against the photo")).to_be_disabled()
        assert page.evaluate("document.body.scrollWidth") == width
        browser.close()


def test_real_bill_review_requires_other_ocr_lines_to_be_checked(base_url):
    import base64

    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 900})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00\nTOTAL 20.00", "requires_review": True, "provider": "Groq"
        }))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        printed_total = page.get_by_label("Printed bill total")
        expect(printed_total).to_have_value("20.00")
        item = page.get_by_role("group", name="Item 1", exact=True)
        item.get_by_label("I checked this item against the photo").check()
        check = page.get_by_role("button", name="Check confirmed items")
        expect(check).to_be_disabled()
        page.get_by_text("1 other OCR line to inspect").click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        expect(check).to_be_disabled()
        page.get_by_label("I checked the printed total against the photo").check()
        expect(check).to_be_enabled()
        check.click()
        expect(page.get_by_text("Printed bill total: ₹20.00")).to_be_visible()
        printed_total.fill("21.00")
        expect(page.get_by_label("I checked the printed total against the photo")).not_to_be_checked()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_have_count(0)
        browser.close()


def test_pwa_installation_metadata_and_offline_sample(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        context = browser.new_context(viewport={"width": 360, "height": 800})
        page = context.new_page()
        page.goto(base_url)
        manifest_link = page.locator('link[rel="manifest"]')
        expect(manifest_link).to_have_attribute("href", "/manifest.webmanifest")
        manifest = context.request.get(base_url + "/manifest.webmanifest").json()
        assert manifest["display"] == "standalone"
        assert {icon["sizes"] for icon in manifest["icons"]} >= {"192x192", "512x512"}
        for name in ["Try a sample", "Find a Kendra", "Sources", "Install app"]:
            button = page.get_by_role("button", name=name, exact=True)
            expect(button.locator("svg")).to_be_visible()
        assert "\u00c2" not in page.locator("body").inner_text()
        assert "\u00e2\u201a" not in page.locator("body").inner_text()
        page.evaluate("navigator.serviceWorker.ready")
        page.wait_for_function("navigator.serviceWorker.controller !== null")
        session = context.new_cdp_session(page)
        errors = session.send("Page.getInstallabilityErrors")["installabilityErrors"]
        # Playwright's isolated context is incognito; all app requirements must still pass.
        assert {error["errorId"] for error in errors} <= {"in-incognito"}
        await_keys = """async () => {
            const keys = await caches.keys();
            return (await Promise.all(keys.map(async name =>
                (await (await caches.open(name)).keys()).map(request => request.url)))).flat();
        }"""
        assert all("/api/" not in url and "/healthz" not in url for url in page.evaluate(await_keys))
        context.set_offline(True)
        page.reload()
        page.get_by_role("button", name="Try a sample", exact=True).click()
        expect(page.get_by_role("button", name=re.compile("Hospital bill"))).to_be_visible()
        assert page.evaluate("document.body.scrollWidth") == 360
        browser.close()


def test_kendra_search_uses_official_directory(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=kendra")
        assert "Sample Kendra" not in page.locator("body").inner_text()
        page.get_by_label("PIN code").fill("560001")
        page.get_by_role("button", name="Show PIN for locator").click()
        expect(page.get_by_role("link", name="Open PMBI Kendra locator")).to_have_attribute(
            "href", "https://janaushadhi.gov.in/locate-kendra"
        )
        expect(page.get_by_text("Your PIN:", exact=False)).to_contain_text("560001")
        assert page.evaluate("document.body.scrollWidth") == 360
        browser.close()

def test_sources_disclose_sample_and_missing_official_data(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=sources")
        expect(page.get_by_text("Sample bills and reference prices")).to_be_visible()
        expect(page.get_by_text("No verified snapshot in MediFair").first).to_be_visible()
        assert "Current" not in page.locator(".screen-sources").inner_text()
        browser.close()


def test_phone_back_returns_to_previous_app_screen(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url)
        page.get_by_role("button", name="Find a Kendra").click()
        expect(page.get_by_role("heading", name="Find a Jan Aushadhi Kendra")).to_be_visible()
        page.go_back()
        expect(page.get_by_role("button", name="Find a Kendra")).to_be_visible()
        page.get_by_role("button", name="Try a sample").click()
        page.get_by_role("button", name=re.compile("Hospital bill")).click()
        page.go_back()
        expect(page.get_by_role("button", name=re.compile("Hospital bill"))).to_be_visible()
        browser.close()

def test_capture_rotation_and_crop_reset_consent(base_url):
    import base64

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.goto(base_url + "/?screen=capture")
        image = base64.b64decode(page.evaluate("""() => {
            const canvas = document.createElement('canvas');
            canvas.width = 120; canvas.height = 80;
            const context = canvas.getContext('2d');
            context.fillStyle = 'white'; context.fillRect(0, 0, 120, 80);
            return canvas.toDataURL('image/png').split(',')[1];
        }"""))
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        consent = page.get_by_role("checkbox")
        expect(consent).to_be_disabled()
        page.get_by_role("button", name="Preview exact image").click()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        consent.check()
        page.get_by_role("button", name="Rotate right").click()
        expect(consent).not_to_be_checked()
        expect(consent).to_be_disabled()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_have_count(0)
        page.get_by_role("button", name="Crop photo").click()
        expect(page.get_by_text("Drag across the photo to select the area to keep.")).to_be_visible()
        expect(page.get_by_role("button", name="Cancel crop")).to_be_visible()
        page.get_by_role("button", name="Cancel crop").click()
        page.get_by_role("button", name="Crop photo").click()
        canvas = page.locator(".capture-canvas-wrap canvas")
        bounds = canvas.bounding_box()
        page.mouse.move(bounds["x"] + 10, bounds["y"] + 10)
        page.mouse.down()
        page.mouse.move(bounds["x"] + 120, bounds["y"] + 120)
        page.mouse.up()
        expect(consent).not_to_be_checked()
        assert canvas.evaluate("canvas => canvas.width") < 80
        assert canvas.evaluate("canvas => canvas.height") < 120
        page.get_by_role("button", name="Preview exact image").click()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        expect(consent).to_be_enabled()
        browser.close()


@pytest.mark.parametrize("first_failure", ["cancel", "network"])
def test_ocr_upload_can_retry_without_reselecting_image(base_url, first_failure):
    import base64

    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.set_default_timeout(5000)
        calls = []

        def provider(route):
            calls.append(route)
            if len(calls) == 1:
                if first_failure == "network":
                    route.abort("failed")
                return
            route.fulfill(json={"text": "RETRY ITEM 1 5.00 5.00", "requires_review": True})

        page.route("**/api/v1/extractions", provider)
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        if first_failure == "cancel":
            expect(page.get_by_role("button", name="Cancel reading")).to_be_visible()
            expect(page.get_by_role("status")).to_contain_text(
                re.compile("Sending image|Reading bill text")
            )
            page.get_by_role("button", name="Cancel reading").click()
        expect(page.get_by_role("button", name="Retry reading")).to_be_visible()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        page.get_by_role("button", name="Retry reading").click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("RETRY ITEM 1 5.00 5.00")
        assert len(calls) == 2
        browser.close()
