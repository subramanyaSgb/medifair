"""FR-74: show known deployment state without claiming live OCR uptime."""
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url


def test_sources_can_recheck_and_distinguish_disabled_from_unreachable(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 700}, service_workers="block")
        service = {"http": 503, "value": {}}

        def response(route):
            route.fulfill(status=service["http"], json=service["value"])

        page.route("**/healthz", response)
        page.goto(base_url + "/?screen=sources")
        status = page.get_by_role("status")
        expect(status).to_have_text("Could not check current upload status.")
        expect(page.get_by_text("Groq and OCR.space", exact=False)).to_be_visible()
        no_price_data = page.get_by_text("No official medicine price dataset", exact=False)
        expect(no_price_data).to_be_visible()

        service.update(http=200, value={"status": "ok", "uploads_enabled": False, "uploads_disabled": True})
        button = page.get_by_role("button", name="Check upload status")
        button.focus()
        page.keyboard.press("Enter")
        expect(status).to_have_text("Bill uploads are paused. Samples still work.")
        expect(button).to_be_focused()

        service["value"] = {"status": "ok", "uploads_enabled": False, "uploads_disabled": False}
        button.click()
        expect(status).to_have_text("Bill uploads are not configured on this deployment.")

        service["value"] = {"status": "ok", "uploads_enabled": True, "uploads_disabled": False}
        button.click()
        expect(status).to_have_text("Bill uploads are enabled. Provider availability has not been tested.")
        service["value"] = {"status": "ok", "uploads_enabled": True, "uploads_disabled": True}
        button.click()
        expect(status).to_have_text("Could not check current upload status.")
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()


@pytest.mark.parametrize("width", [320, 1440])
def test_sources_link_to_official_price_help_without_sending_bill_data(base_url, width):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 850})
        external = []
        page.on("request", lambda request: external.append(request.url)
                     if request.url.startswith("https://nppa.gov.in/") else None)
        page.goto(base_url + "/?screen=sources")
        info = page.get_by_role("region", name="Official medicine price help")
        expect(info).to_be_visible()
        expect(info).to_contain_text("A difference in the bill’s arithmetic is not proof of overcharging.")
        expect(info).to_contain_text("MediFair does not verify medicine prices or file complaints.")
        link = info.get_by_role("link", name="Open NPPA’s Pharma Sahi Daam")
        expect(link).to_have_attribute("href", "https://nppa.gov.in/en/pharma_sahi_daam")
        expect(link).to_have_attribute("target", "_blank")
        expect(link).to_have_attribute("rel", "noopener noreferrer")
        assert not external
        assert page.evaluate("document.body.scrollWidth") == width
        browser.close()


def test_sources_show_known_offline_without_reusing_an_old_status(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 700}, service_workers="block")
        requests = []

        def response(route):
            requests.append(route.request.url)
            route.fulfill(json={"status": "ok", "uploads_enabled": True, "uploads_disabled": False})

        page.route("**/healthz", response)
        page.goto(base_url + "/?screen=sources")
        status = page.get_by_role("status")
        button = page.get_by_role("button", name="Check upload status")
        enabled = "Bill uploads are enabled. Provider availability has not been tested."
        expect(status).to_have_text(enabled)
        initial_requests = len(requests)

        page.context.set_offline(True)
        expect(status).to_have_text("You’re offline. Reconnect and check upload status again.")
        button.focus()
        page.keyboard.press("Enter")
        expect(status).to_have_text("You’re offline. Reconnect and check upload status again.")
        expect(button).to_be_focused()
        assert len(requests) == initial_requests

        page.context.set_offline(False)
        expect(status).not_to_have_text(enabled)
        assert len(requests) == initial_requests
        page.keyboard.press("Enter")
        expect(status).to_have_text(enabled)
        assert len(requests) == initial_requests + 1
        browser.close()
