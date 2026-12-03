import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


@pytest.mark.parametrize("width", [320, 1440])
def test_clear_dialog_has_safe_keyboard_navigation_and_restores_focus(base_url, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 600})
        page.goto(base_url + "/?screen=review")
        trigger = page.get_by_role("button", name="Clear bill", exact=True)
        trigger.focus()
        page.keyboard.press("Enter")
        modal = page.get_by_role("dialog", name="Clear this bill?")
        cancel = modal.get_by_role("button", name="Cancel")
        clear = modal.get_by_role("button", name="Clear bill", exact=True)
        expect(modal).to_be_visible()
        expect(cancel).to_be_focused(timeout=1500)
        assert page.evaluate("document.documentElement.scrollWidth") == width
        page.keyboard.press("Tab")
        expect(clear).to_be_focused()
        page.keyboard.press("Tab")
        expect(cancel).to_be_focused()
        page.keyboard.press("Shift+Tab")
        expect(clear).to_be_focused()
        page.keyboard.press("Escape")
        expect(modal).to_be_hidden()
        expect(trigger).to_be_focused()
        expect(page.get_by_role("heading", name="Did we read it right?")).to_be_visible()
        page.keyboard.press("Enter")
        expect(cancel).to_be_focused()
        page.keyboard.press("Enter")
        expect(modal).to_be_hidden()
        expect(trigger).to_be_focused()
        browser.close()


def test_navigation_places_keyboard_focus_on_new_screen_heading(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.goto(base_url)
        page.get_by_role("button", name="Try a sample").focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Pick a sample bill")).to_be_focused(timeout=1500)
        page.go_back()
        expect(page.get_by_role("heading", name="Is your medicine bill fair?")).to_be_focused()
        browser.close()
