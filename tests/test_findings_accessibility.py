import os
import re

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


@pytest.mark.parametrize("width", [320, 360, 390, 768, 1024, 1440])
def test_findings_filters_are_visible_and_have_an_announced_result(base_url, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 760})
        page.set_default_timeout(3500)
        page.goto(base_url + "/?screen=findings")
        expect(page.get_by_role("heading", name="Bill findings")).to_be_visible(timeout=1500)
        group = page.get_by_role("group", name="Filter findings")
        buttons = group.get_by_role("button")
        expect(buttons).to_have_count(4)
        assert group.evaluate("group => group.scrollWidth <= group.clientWidth")
        assert page.evaluate("document.body.scrollWidth") == width
        all_findings, missing = buttons.nth(0), buttons.nth(2)
        expect(all_findings).to_have_attribute("aria-pressed", "true")
        missing.focus()
        page.keyboard.press("Enter")
        expect(missing).to_be_focused()
        expect(missing).to_have_attribute("aria-pressed", "true")
        expect(all_findings).to_have_attribute("aria-pressed", "false")
        count = int(missing.inner_text().split()[-1])
        expect(page.get_by_role("status")).to_have_text(f"Findings shown: {count}")
        browser.close()


def test_focus_moves_to_findings_heading_after_confirmed_sample_review(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.goto(base_url)
        page.get_by_role("button", name="Try a sample").click()
        page.get_by_role("button", name="Clean bill", exact=False).click()
        unconfirmed = page.get_by_role("button", name=re.compile("^Confirm line "))
        expect(unconfirmed).to_have_count(3)
        for _ in range(3):
            unconfirmed.first.click()
        page.get_by_role("button", name="Check prices").click()
        expect(page.get_by_role("heading", name="Bill findings")).to_be_focused(timeout=3000)
        browser.close()
