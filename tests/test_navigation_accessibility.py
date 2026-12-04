import base64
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


def test_preparing_bill_rows_focuses_the_review_heading_without_confirming_items(base_url):  # noqa: F811

    png = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 750})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(
            json={"text": "FICTIONAL ITEM 2 10.00 20.00"},
        ))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": png}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        prepare = page.get_by_role("button", name="Prepare bill items")
        prepare.focus()
        page.keyboard.press("Enter")
        expect(page.get_by_role("heading", name="Check every item against your photo")).to_be_focused()
        expect(page.get_by_label("I checked this item against the photo")).not_to_be_checked()
        expect(page.get_by_role("button", name="Check confirmed items")).to_be_disabled()
        browser.close()


@pytest.mark.parametrize("width", [320, 1024])
def test_language_information_has_its_visible_name_and_does_not_promise_a_switch(base_url, width):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": width, "height": 750})
        page.goto(base_url + "/?screen=home")
        language = page.get_by_role("button", name="English: language availability", exact=True)
        expect(language).to_have_text("English")
        language.press("Enter")
        expect(page.get_by_role("status").filter(has_text="Hindi and Kannada")).to_be_visible()
        expect(language).to_be_focused()
        assert page.evaluate("document.documentElement.lang") == "en"
        assert page.evaluate("document.documentElement.scrollWidth") == width
        browser.close()
