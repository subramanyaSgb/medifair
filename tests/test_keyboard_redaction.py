import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401
from test_pdf_capture import synthetic_pdf


@pytest.mark.parametrize("width", [320, 1024])
def test_keyboard_redaction_is_local_and_requires_new_preview(base_url, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 900})
        sent = []
        page.route("**/api/v1/extractions", lambda route: (sent.append(route.request.url), route.abort()))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "fake.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        consent = page.get_by_role("checkbox")
        consent.check()

        toggle = page.get_by_role("button", name="Black out an area with the keyboard")
        toggle.press("Enter")
        group = page.get_by_role("group", name="Blackout area")
        for label, value in [("Left edge (%)", "10"), ("Top edge (%)", "10"),
                             ("Right edge (%)", "30"), ("Bottom edge (%)", "30")]:
            group.get_by_label(label, exact=True).fill(value)
        apply = group.get_by_role("button", name="Apply blackout")
        left = group.get_by_label("Left edge (%)", exact=True)
        left.fill("35")
        expect(apply).to_be_disabled()
        left.fill("10")
        expect(apply).to_be_enabled()
        apply.press("Enter")
        expect(toggle).to_be_focused()
        expect(consent).not_to_be_checked()
        expect(consent).to_be_disabled()
        expect(page.get_by_alt_text("Exact image for page 2")).to_have_count(0)
        expect(page.get_by_alt_text("Exact image for page 1")).to_be_visible()
        canvas = page.locator(".capture-canvas-wrap canvas")
        pixel = "(c) => c.getContext('2d').getImageData(c.width * .2, c.height * .2, 1, 1).data[0]"
        assert canvas.evaluate(pixel) == 0
        page.get_by_role("button", name="Page 1", exact=True).click()
        assert canvas.evaluate(pixel) == 255
        assert page.evaluate("document.body.scrollWidth") == width
        assert sent == []
        browser.close()
