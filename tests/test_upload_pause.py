"""Known server-side pauses and canceled checks keep fictional images local."""
import base64
import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
)


def test_known_deployment_pause_keeps_prepared_image_local(base_url, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "1")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800}, service_workers="block")
        attempted = []

        def prevent_request(route):
            attempted.append(route.request.method)
            route.fulfill(json={"text": "FICTIONAL ITEM 1 2.00 2.00"})

        page.route("**/api/v1/extractions", prevent_request)
        with page.expect_response("**/healthz") as check_status:
            page.goto(base_url + "/?screen=capture")
        service_status = check_status.value.json()
        assert service_status["uploads_disabled"] and not service_status["uploads_enabled"]
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        consent = page.get_by_role("checkbox")
        if consent.is_enabled():
            consent.check()
        send = page.get_by_role("button", name="Read redacted bill")
        if send.is_enabled():
            send.click()
            expect(page.get_by_text("This image was not sent.", exact=False).or_(
                page.get_by_role("button", name="Retry reading")
            ).first).to_be_visible()
        assert not attempted, "The browser attempted to send an image during the explicit pause."
        expect(page.get_by_text("This image was not sent.", exact=False)).to_be_visible()
        expect(consent).not_to_be_checked()
        expect(page.get_by_alt_text("Exact image to be sent for reading")).to_be_visible()
        retry = page.get_by_role("button", name="Retry reading")
        expect(retry).to_be_disabled()
        monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "0")
        expect(retry).to_be_disabled()
        consent.check()
        retry.click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("FICTIONAL ITEM 1 2.00 2.00")
        assert attempted == ["POST"]
        browser.close()


def test_canceling_status_check_ignores_a_late_available_result(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(service_workers="block")
        sent = []

        def intercept(route):
            sent.append(route.request.method)
            route.fulfill(json={"text": "FICTIONAL ITEM 1 2.00 2.00"})

        page.route("**/api/v1/extractions", intercept)
        page.goto(base_url + "/?screen=capture")
        page.evaluate("""() => {
            const original = window.fetch;
            window.fetch = (...args) => args[0] === '/healthz'
              ? new Promise(resolve => {
                window.releaseOldStatus = () => {
                  resolve(Response.json({status:'ok',uploads_disabled:false,uploads_enabled:true}));
                  return new Promise(done => setTimeout(done,0));
                };
              })
              : original(...args);
        }""")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        consent = page.get_by_role("checkbox")
        consent.check()
        page.get_by_role("button", name="Read redacted bill").click()
        expect(page.get_by_text("Checking upload status…", exact=True)).to_be_visible()
        page.get_by_role("button", name="Cancel reading").click()
        page.evaluate("window.releaseOldStatus()")
        expect(consent).not_to_be_checked()
        expect(page.get_by_role("button", name="Retry reading")).to_be_disabled()
        assert not sent
        browser.close()


def test_unavailable_pause_status_does_not_send_an_image(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(service_workers="block")
        attempted = []

        def stub(route):
            attempted.append(route.request.method)
            route.abort()

        page.route("**/api/v1/extractions", stub)
        page.route("**/healthz", lambda route: route.fulfill(status=503, json={}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": PNG}
        )
        page.get_by_role("button", name="Preview exact image").click()
        consent = page.get_by_role("checkbox")
        consent.check()
        page.get_by_role("button", name="Read redacted bill").click()
        expect(page.get_by_text("Could not check whether uploads are paused.", exact=False)).to_be_visible()
        expect(consent).not_to_be_checked()
        assert not attempted
        browser.close()
