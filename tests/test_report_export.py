"""FR-60–66: export only the current confirmed bill arithmetic, locally."""
import base64
import os
from datetime import date

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url


def test_confirmed_arithmetic_download_is_private_and_printable(base_url, tmp_path):
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00\nTOTAL 19.00",
            "requires_review": True,
        }))
        page.goto(base_url + "/?screen=capture")
        export = page.get_by_role("button", name="Download printable report")
        draft = page.get_by_text("Preview clarification letter draft", exact=True)
        expect(draft).to_have_count(0)
        expect(export).to_have_count(0)
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 1", exact=True)
        item.get_by_label("Description", exact=True).fill("TEST <img src=https://example.invalid>")
        item.get_by_label("I checked this item against the photo").check()
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("1 other OCR line to inspect", exact=True).click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        expect(export).to_have_count(0)
        page.get_by_role("button", name="Check confirmed items").click()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        draft.click()
        with page.expect_download() as letter:
            page.get_by_role("button", name="Download letter draft").click()
        letter_path = tmp_path / "draft.txt"
        assert letter.value.suggested_filename == "medifair-bill-clarification-draft.txt"
        letter.value.save_as(letter_path)
        letter_text = letter_path.read_text(encoding="utf-8")
        assert "₹20.00" in letter_text and "₹19.00" in letter_text
        assert "not a claim of overcharging" in letter_text
        assert "<img" not in letter_text
        with page.expect_download() as result:
            export.click(timeout=1500)
        downloaded = result.value
        assert downloaded.suggested_filename == "medifair-arithmetic-report.html"
        output = tmp_path / downloaded.suggested_filename
        downloaded.save_as(output)
        raw = output.read_text(encoding="utf-8")
        assert "<img " not in raw
        assert "data:image" not in raw
        opened = browser.new_page(viewport={"width": 360, "height": 800})
        requests = []
        opened.on("request", lambda request: requests.append(request.url))
        opened.goto(output.as_uri())
        expect(opened.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        expect(opened.get_by_role("table")).to_contain_text("TEST <img src=https://example.invalid>")
        expect(opened.get_by_role("table")).to_contain_text("₹20.00")
        expect(opened.get_by_text("Item sum minus printed total: ₹1.00")).to_be_visible()
        expect(opened.get_by_text("User-confirmed bill entries", exact=False)).to_be_visible()
        expect(opened.get_by_text(date.today().isoformat(), exact=False)).to_be_visible()
        expect(opened.get_by_text("Medicine price comparison not available")).to_be_visible()
        assert not [url for url in requests if url.startswith(("http:", "https:"))]
        assert opened.evaluate("document.body.scrollWidth") == 360
        assert opened.pdf().startswith(b"%PDF-")
        item.get_by_label("Amount", exact=True).fill("21.00")
        expect(draft).to_have_count(0)
        expect(export).to_have_count(0)
        browser.close()


def test_confirmed_report_downloads_pdf_and_preserves_printable_html(base_url, tmp_path):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(accept_downloads=True, viewport={"width": 390, "height": 900})
        page.route(
            "**/api/v1/extractions", lambda route: route.fulfill(json={"text": "FICTIONAL A 2 10.00 20.00"})
        )
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files({
            "name": "fictional.png", "mimeType": "image/png", "buffer": base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
        })
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_role("button", name="Download PDF report")).to_have_count(0)
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_role("button", name="Check confirmed items").click()
        with page.expect_download() as downloaded:
            page.get_by_role("button", name="Download PDF report").click()
        download = downloaded.value
        assert download.suggested_filename == "medifair-arithmetic-report.pdf"
        target = tmp_path / download.suggested_filename
        download.save_as(target)
        assert target.read_bytes().startswith(b"%PDF-1.4")
        expect(page.get_by_role("button", name="Download printable report")).to_be_visible()
        browser.close()


def test_web_share_passes_only_the_current_confirmed_html_file(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.add_init_script("""(() => {
          Object.defineProperty(navigator,'canShare',{value:data=>data.files[0].type==='text/html'});
          Object.defineProperty(navigator,'share',{value:async data=>{
            window.sharedReport={name:data.files[0].name,text:await data.files[0].text()};
            document.documentElement.dataset.testShareReady="yes";
          }});
        })()""")
        page.route("**/api/v1/extractions", lambda route: route.fulfill(
            json={"text": "FICTIONAL A 2 10.00 20.00\nPRIVATE OCR HEADER"}
        ))
        page.goto(base_url + "/?screen=capture")
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
        )
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": png}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_role("button", name="Share report file")).to_have_count(0)
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_text("1 other OCR line to inspect").click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        page.get_by_role("button", name="Check confirmed items").click()
        page.get_by_role("button", name="Share report file").click()
        expect(page.locator("html")).to_have_attribute("data-test-share-ready", "yes")
        shared = page.evaluate("window.sharedReport")
        assert shared["name"] == "medifair-arithmetic-report.html"
        assert "FICTIONAL A" in shared["text"]
        assert "PRIVATE OCR HEADER" not in shared["text"]
        assert "data:image" not in shared["text"]
        browser.close()


def test_old_pdf_work_cannot_block_a_newly_checked_report(base_url):
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(accept_downloads=True)
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "FICTIONAL REPORT LINE 2 10.00 20.00",
        }))
        page.goto(base_url + "/?screen=capture")
        page.evaluate("""() => {
            const renderer = MediFairArithmeticPdf;
            window.pdfRendering = [];
            window.finishOldPdf = null;
            globalThis.MediFairArithmeticPdf = {create: (report, isCurrent) => {
                window.pdfRendering.push(report.total);
                if (window.pdfRendering.length === 1) {
                    window.oldPdfIsCurrent = isCurrent;
                    return new Promise(resolve => {
                        window.finishOldPdf = async () => {
                            resolve(await renderer.create(report));
                            await new Promise(done => setTimeout(done, 0));
                        };
                    });
                }
                return renderer.create(report, isCurrent);
            }};
        }""")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "fictional.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        confirm = page.get_by_label("I checked this item against the photo")
        check = page.get_by_role("button", name="Check confirmed items")
        pdf = page.get_by_role("button", name="Download PDF report")
        confirm.check()
        check.click()
        pdf.click()
        expect(page.get_by_role("button", name="Preparing PDF")).to_be_disabled()
        page.get_by_label("Amount", exact=True).fill("21.00")
        confirm.check()
        check.click()
        expect(page.get_by_text("Entered item total: ₹21.00")).to_be_visible()
        expect(pdf).to_be_enabled(timeout=2000)
        downloads = []
        page.on("download", lambda item: downloads.append(item.suggested_filename))
        with page.expect_download() as current:
            pdf.click()
        assert current.value.path().read_bytes().startswith(b"%PDF-1.4")
        assert page.evaluate("window.pdfRendering") == ["20.00", "21.00"]
        assert page.evaluate("window.oldPdfIsCurrent()") is False
        page.evaluate("window.finishOldPdf()")
        assert downloads == ["medifair-arithmetic-report.pdf"]
        browser.close()
