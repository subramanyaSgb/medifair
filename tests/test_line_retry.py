import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


def test_one_targeted_read_sends_only_exact_preview_after_new_consent(base_url, monkeypatch):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        sent = []

        def read(route):
            sent.append(route.request.post_data_json)
            text = "NEW OCR TEXT 1 3.00 3.00" if len(sent) > 1 else "SAMPLE LINE 1 5.00 5.00"
            route.fulfill(json={"text": text, "provider": "Groq"})

        page.route("**/api/v1/extractions", read)
        page.goto(base_url + "/?screen=capture")
        page.evaluate("""() => {
            const createUrl = URL.createObjectURL.bind(URL);
            window.exactPhotos = new Map();
            URL.createObjectURL = file => {
                const url = createUrl(file);
                window.exactPhotos.set(url, file);
                return url;
            };
        }""")
        data = page.evaluate("""() => {
            const canvas = document.createElement('canvas');
            canvas.width = 400; canvas.height = 400;
            const ctx = canvas.getContext('2d'); ctx.fillStyle = '#eee';
            ctx.fillRect(0, 0, 400, 400);
            return canvas.toDataURL('image/png').split(',')[1];
        }""")
        picker = page.get_by_label("Choose bill photo or PDF")
        picker.set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": base64.b64decode(data)}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        photo = page.get_by_alt_text("Edited bill sent for reading")
        page.get_by_role("button", name="Select photo area for item 1").click()
        box = photo.bounding_box()
        page.mouse.move(box["x"] + box["width"] * 0.12, box["y"] + box["height"] * 0.12)
        page.mouse.down()
        page.mouse.move(box["x"] + box["width"] * 0.72, box["y"] + box["height"] * 0.42)
        page.mouse.up()
        confirmed = page.get_by_label("I checked this item against the photo")
        confirmed.check()
        reopen = page.get_by_role("button", name="Re-read this photo area")
        reopen.press("Enter")
        consent = page.get_by_label("I inspected this exact crop")
        expect(consent).to_be_focused()
        page.get_by_role("button", name="Close re-read").press("Enter")
        expect(reopen).to_be_focused()
        reopen.press("Enter")
        expect(consent).to_be_focused()
        retry = page.get_by_role("button", name="Send this crop for re-reading")
        expect(retry).to_be_disabled()
        crop = page.get_by_alt_text("Exact JPEG crop for re-reading")
        bytes_text = crop.evaluate("""async img => {
            const bytes = new Uint8Array(await window.exactPhotos.get(img.src).arrayBuffer());
            return btoa(Array.from(bytes, b => String.fromCharCode(b)).join(''));
        }""")
        assert len(sent) == 1
        page.context.set_offline(True)
        consent.check()
        retry.click()
        expect(page.get_by_text("You’re offline. This crop was not sent.", exact=False)).to_be_visible()
        expect(consent).not_to_be_checked()
        expect(consent).to_be_focused()
        expect(retry).to_be_disabled()
        expect(crop).to_be_visible()
        assert len(sent) == 1

        page.context.set_offline(False)
        monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "1")
        consent.check()
        retry.click()
        expect(page.get_by_text("Uploads are paused. This crop was not sent.", exact=False)).to_be_visible()
        expect(consent).not_to_be_checked()
        expect(consent).to_be_focused()
        expect(retry).to_be_disabled()
        assert len(sent) == 1

        monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "0")
        consent.check()
        retry.click()
        expect(page.get_by_text("NEW OCR TEXT 1 3.00 3.00", exact=True)).to_be_visible()
        notice = page.get_by_text("Re-read suggestion is ready.", exact=False)
        expect(notice).to_have_attribute("role", "status")
        assert len(sent) == 2
        assert sent[1] == {
            "image": f"data:image/jpeg;base64,{bytes_text}", "consent": True, "mode": "line_retry"
        }
        assert sent[0]["image"] != sent[1]["image"]
        expect(page.get_by_label("Description", exact=True)).to_have_value("SAMPLE LINE")
        expect(confirmed).to_be_checked()
        expect(retry).to_have_count(0)
        expect(reopen).to_be_disabled()
        close = page.get_by_role("button", name="Close re-read")
        expect(close).to_be_focused()
        close.press("Enter")
        expect(page.get_by_label("Description", exact=True)).to_be_focused()
        assert len(sent) == 2
        browser.close()


def test_keyboard_item_crop_is_local_and_retry_still_requires_new_consent(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 900})
        sent = []

        def read(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"text": "KEYBOARD TEST 1 5.00 5.00"})

        page.route("**/api/v1/extractions", read)
        page.goto(base_url + "/?screen=capture")
        data = page.evaluate("""() => {
            const c = document.createElement('canvas');
            c.width = c.height = 200;
            const ctx = c.getContext('2d');
            ctx.fillStyle = '#eee'; ctx.fillRect(0, 0, 200, 200);
            ctx.fillStyle = '#111'; ctx.fillRect(20, 20, 120, 60);
            return c.toDataURL('image/png').split(',')[1];
        }""")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": base64.b64decode(data)}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        checked = page.get_by_label("I checked this item against the photo")
        checked.check()
        choose = page.get_by_role("button", name="Select photo area with keyboard for item 1")
        expect(choose).to_be_enabled(timeout=5000)
        choose.press("Enter")
        area = page.get_by_role("group", name="Keyboard photo area for item 1")
        expect(area.get_by_label("Left edge (%)")).to_be_focused()
        add = area.get_by_role("button", name="Attach local photo area")
        for name, value in (("Left", "10"), ("Top", "10"), ("Right", "5"), ("Bottom", "40")):
            area.get_by_label(name + " edge (%)").fill(value)
        expect(add).to_be_disabled()
        area.get_by_label("Right edge (%)").fill("70")
        expect(add).to_be_enabled()
        add.press("Enter")
        expect(choose).to_be_focused()
        expect(area).to_have_count(0)
        crop = page.get_by_alt_text("Photo area for item 1")
        expect(crop).to_be_visible()
        crop.evaluate("img => img.decode()")
        assert crop.evaluate("img => [img.naturalWidth, img.naturalHeight]") == [120, 60]
        assert len(sent) == 1
        expect(checked).not_to_be_checked()
        page.get_by_role("button", name="Re-read this photo area").press("Enter")
        expect(page.get_by_alt_text("Exact JPEG crop for re-reading")).to_be_visible()
        expect(page.get_by_role("button", name="Send this crop for re-reading")).to_be_disabled()
        assert len(sent) == 1
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()
