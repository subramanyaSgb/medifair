"""Keep release information understandable without hover or relying on browser-specific naming."""
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url


@pytest.mark.parametrize("screen", ["landing", "capture"])
def test_stale_release_has_readable_update_text_without_forcing_reload(base_url, screen):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800}, service_workers="block")
        navigations = []
        page.on("request", lambda request: navigations.append(request.url)
                if request.is_navigation_request() else None)
        page.route("**/healthz", lambda route: route.fulfill(
            json={"status": "ok", "version": "99.0.0", "commit": "test-version"}
        ))
        page.goto(base_url + "/?screen=" + screen)
        label = page.locator(".release-version")
        expect(label).not_to_have_attribute("aria-label", "Application version")
        expect(label).to_contain_text("Application version")
        notice = label.locator("[aria-live=polite]")
        expect(notice).to_have_text("Update available. Finish your current work before reloading.")
        assert "Update available." in label.aria_snapshot()
        assert page.evaluate("document.body.scrollWidth") == 320
        assert len(navigations) == 1
        browser.close()


@pytest.mark.parametrize("remote_version", [[], "0.1.99", "0.2.9"])
def test_invalid_or_older_release_version_does_not_suggest_reload(base_url, remote_version):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.route("**/healthz", lambda route: route.fulfill(
            json={"status": "ok", "version": remote_version, "commit": "test-version"}
        ))
        page.goto(base_url)
        label = page.locator(".release-version")
        expect(label).to_have_attribute("title", "Deployment test-ve")
        expect(label.locator("[aria-live=polite]")).to_have_text("")
        expect(label).not_to_contain_text("*")
        browser.close()
