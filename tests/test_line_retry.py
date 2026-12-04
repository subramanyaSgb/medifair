import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


def test_one_targeted_read_sends_only_exact_preview_after_new_consent(base_url):  # noqa: F811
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
        page.get_by_role("button", name="Re-read this photo area").click()
        retry = page.get_by_role("button", name="Send this crop for re-reading")
        expect(retry).to_be_disabled()
        crop = page.get_by_alt_text("Exact JPEG crop for re-reading")
        bytes_text = crop.evaluate("""async img => {
            const bytes = new Uint8Array(await window.exactPhotos.get(img.src).arrayBuffer());
            return btoa(Array.from(bytes, b => String.fromCharCode(b)).join(''));
        }""")
        assert len(sent) == 1
        page.get_by_label("I inspected this exact crop").check()
        retry.click()
        expect(page.get_by_text("NEW OCR TEXT 1 3.00 3.00", exact=True)).to_be_visible()
        assert len(sent) == 2
        assert sent[1] == {
            "image": f"data:image/jpeg;base64,{bytes_text}", "consent": True, "mode": "line_retry"
        }
        assert sent[0]["image"] != sent[1]["image"]
        expect(page.get_by_label("Description", exact=True)).to_have_value("SAMPLE LINE")
        expect(page.get_by_label("I checked this item against the photo")).not_to_be_checked()
        expect(retry).to_have_count(0)
        expect(page.get_by_role("button", name="Re-read this photo area")).to_be_disabled()
        browser.close()
