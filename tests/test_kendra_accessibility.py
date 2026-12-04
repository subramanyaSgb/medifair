"""The local PIN helper must never show a stale result or search remotely."""
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1024, 1440])
def test_pin_keyboard_errors_and_result_invalidation(base_url, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 720})
        page.set_default_timeout(2500)
        external = []

        def intercept(route):
            external.append(route.request.url)
            route.abort()

        page.route("https://janaushadhi.gov.in/**", intercept)
        page.goto(base_url + "/?screen=kendra")
        pin = page.get_by_role("textbox", name="PIN code")
        pin.fill("5600")
        pin.press("Enter")
        error = page.get_by_role("alert")
        expect(error).to_have_text("Enter a six-digit PIN code.")
        expect(pin).to_be_focused()
        expect(pin).to_have_attribute("aria-invalid", "true")
        expect(pin).to_have_accessible_description("Enter a six-digit PIN code.")
        pin.fill("560100")
        pin.press("Enter")
        result = page.get_by_role("link", name="Open PMBI Kendra locator")
        expect(result).to_be_visible()
        expect(page.get_by_role("status")).to_contain_text("5 6 0 1 0 0")
        expect(pin).to_have_attribute("aria-invalid", "false")
        pin.fill("560101")
        expect(result).to_have_count(0)
        page.get_by_role("button", name="Show PIN for locator").click()
        expect(result).to_be_visible()
        expect(page.get_by_role("status")).to_contain_text("5 6 0 1 0 1")
        assert page.evaluate("document.body.scrollWidth") == width
        assert external == []
        browser.close()
