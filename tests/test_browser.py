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
