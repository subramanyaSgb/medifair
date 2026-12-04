import base64
import os

import pytest
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


def synthetic_pdf(pages=1):
    """Small valid PDF with no private data and a deliberately ignored open action."""
    kids = " ".join(f"{5 + i} 0 R" for i in range(pages))
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>",
        f"<< /Type /Pages /Kids [{kids}] /Count {pages} >>".encode(),
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /S /URI /URI (https://example.invalid/must-not-open) >>",
    ]
    stream = b"BT /F1 20 Tf 20 100 Td (SYNTHETIC BILL 2 10.00 20.00) Tj ET"
    for _ in range(pages):
        objects.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 320 180] /Resources << /Font << /F1 3 0 R >> >> "
            f"/Contents {5 + pages} 0 R >>".encode()
        )
    objects.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
    result = b"%PDF-1.7\n"
    offsets = []
    for index, obj in enumerate(objects, start=1):
        offsets.append(len(result))
        result += f"{index} 0 obj\n".encode() + obj + b"\nendobj\n"
    start = len(result)
    result += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    result += b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets)
    result += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF\n".encode()
    return result


def test_one_page_pdf_is_local_and_only_exact_redacted_jpeg_leaves_after_consent(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 900})
        requests, sent = [], []
        page.on("request", lambda request: requests.append(request.url))
        page.on("worker", lambda worker: requests.append(worker.url))

        def provider(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"text": "SYNTHETIC ITEM 2 10.00 20.00"})

        page.route("**/api/v1/extractions", provider)
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        expect(picker).to_be_visible()
        assert not any("/pdfjs-" in url for url in requests), "PDF engine must stay off the initial screen."
        picker.set_input_files(
            {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf()}
        )
        preview_button = page.get_by_role("button", name="Preview exact image")
        read = page.get_by_role("button", name="Read redacted bill")
        expect(preview_button).to_be_enabled(timeout=15000)
        expect(read).to_be_disabled()
        assert any("/pdfjs-" in url for url in requests), "Choosing the PDF should load the local engine."
        assert not sent
        canvas = page.locator("canvas")
        assert canvas.evaluate("canvas => canvas.width") == 640
        assert canvas.evaluate(
            "canvas => canvas.getContext('2d').getImageData(0, 0, canvas.width, canvas.height).data"
            ".some((channel, index) => index % 4 === 0 && channel < 100)"
        ), "The PDF's printed text should be visibly painted, not a blank page."
        box = canvas.bounding_box()
        page.mouse.move(box["x"] + 10, box["y"] + 10)
        page.mouse.down()
        page.mouse.move(box["x"] + 45, box["y"] + 45)
        page.mouse.up()
        assert canvas.evaluate("canvas => canvas.getContext('2d').getImageData(40,40,1,1).data[0]") == 0

        page.evaluate("""() => {
          const create = URL.createObjectURL.bind(URL);
          URL.createObjectURL = blob => { window.previewBlob = blob; return create(blob); };
        }""")
        preview_button.click()
        preview = page.get_by_alt_text("Exact image to be sent for reading")
        expect(preview).to_be_visible()
        encoded = page.evaluate("""async () => {
          const bytes = new Uint8Array(await window.previewBlob.arrayBuffer());
          return btoa(Array.from(bytes, byte => String.fromCharCode(byte)).join(''));
        }""")
        assert not sent
        page.get_by_role("checkbox").check()
        read.click()
        expect(page.get_by_label("Extracted bill text")).to_have_value("SYNTHETIC ITEM 2 10.00 20.00")
        assert len(sent) == 1
        assert sent[0] == {"image": f"data:image/jpeg;base64,{encoded}", "consent": True}
        assert base64.b64decode(encoded).startswith(b"\xff\xd8\xff")
        assert all(url.startswith((base_url, "blob:", "data:")) for url in requests)
        assert len(page.context.pages) == 1
        assert page.request.get(base_url + "/assets/pdfjs-6.5.438/pdf.worker.min.mjs").headers[
            "content-security-policy"
        ] == "default-src 'none'; script-src 'self'; connect-src 'none'"
        browser.close()


def test_rejects_oversized_pdf_and_corrupt_file_without_consent_or_upload(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        picker.set_input_files(
            {"name": "multi.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(6)}
        )
        expect(page.get_by_role("status")).to_contain_text("This PDF has 6 pages", timeout=15000)
        expect(page.get_by_role("button", name="Preview exact image")).to_be_disabled()
        expect(page.get_by_role("checkbox")).to_be_disabled()
        picker.set_input_files({"name": "broken.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.7\n"})
        expect(page.get_by_role("status")).to_contain_text("This PDF could not be opened", timeout=15000)
        expect(page.get_by_role("button", name="Read redacted bill")).to_be_disabled()
        assert not any("/api/v1/extractions" in url for url in requests)
        browser.close()


def test_multi_page_pdf_requires_each_exact_preview_and_retries_only_failed_page(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 950})
        sent = []

        def provider(route):
            sent.append(route.request.post_data_json)
            if len(sent) == 2:
                route.fulfill(status=503, json={"error": {"message": "Reader temporarily unavailable."}})
            else:
                route.fulfill(json={"text": f"SYNTHETIC ITEM {len(sent)} 10.00 20.00"})

        page.route("**/api/v1/extractions", provider)
        page.goto(base_url + "/?screen=capture")
        page.evaluate("""() => {
          const create = URL.createObjectURL.bind(URL);
          window.exactPreviews = new Map();
          URL.createObjectURL = blob => {
            const url = create(blob);
            window.exactPreviews.set(url, blob);
            return url;
          };
        }""")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "two.pdf", "mimeType": "application/octet-stream", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        read = page.get_by_role("button", name="Read redacted bill")
        consent = page.get_by_role("checkbox")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        expect(consent).to_be_disabled()
        page.get_by_role("button", name="Page 2", exact=True).click()
        canvas = page.locator(".capture-canvas-wrap canvas")
        box = canvas.bounding_box()
        page.mouse.move(box["x"] + 10, box["y"] + 10)
        page.mouse.down()
        page.mouse.move(box["x"] + 50, box["y"] + 50)
        page.mouse.up()
        preview.click()
        expect(consent).to_be_enabled()
        expect(read).to_be_disabled()
        assert not sent
        consent.check()
        page.get_by_role("button", name="Rotate right").click()
        expect(consent).not_to_be_checked()
        expect(consent).to_be_disabled()
        preview.click()
        previews = page.locator(".outgoing-preview img")
        expect(previews).to_have_count(2)
        exact = previews.evaluate_all("""async images => Promise.all(images.map(async image => {
          const bytes = new Uint8Array(await window.exactPreviews.get(image.src).arrayBuffer());
          return 'data:image/jpeg;base64,' + btoa(Array.from(bytes, b => String.fromCharCode(b)).join(''));
        }))""")
        assert exact[0] != exact[1]
        consent.check()
        read.click()
        expect(page.get_by_role("status").filter(has_text="Page 2:")).to_contain_text("Reader temporarily")
        expect(page.get_by_label("Extracted bill text")).to_have_count(0)
        page.get_by_role("button", name="Retry reading").click()
        expect(page.get_by_label("Extracted bill text")).to_have_value(
            "SYNTHETIC ITEM 1 10.00 20.00\n\nSYNTHETIC ITEM 3 10.00 20.00"
        )
        assert sent == [{"image": image, "consent": True} for image in [exact[0], exact[1], exact[1]]]
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_role("button", name="Review page 2")).to_be_enabled()
        first = page.get_by_role("group", name="Item 1", exact=True)
        second = page.get_by_role("group", name="Item 2", exact=True)
        expect(first.get_by_text("Read from page 1")).to_be_visible()
        expect(second.get_by_text("Read from page 2")).to_be_visible()
        second.get_by_role("button", name="View source page 2").click()
        expect(page.get_by_role("button", name="Review page 2")).to_have_attribute("aria-pressed", "true")
        ocr = page.get_by_label("Extracted bill text")
        ocr.fill("MANUALLY EDITED 1 10.00 10.00")
        page.get_by_role("button", name="Prepare bill items").click()
        expect(page.get_by_text("Read from page", exact=False)).to_have_count(0)
        expect(page.get_by_role("button", name="View source page 2")).to_have_count(0)
        browser.close()


def test_labelled_summary_compares_pages_without_inventing_a_duplicate(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 880})
        results = iter(("CHARGE SUMMARY\nTOTAL 20.00", "FICTIONAL SERVICE 2 10.00 20.00\nNET PAYABLE 20"))
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": next(results)}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "summary-and-detail.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        hint = page.get_by_text("Page 1 is labelled as a summary", exact=False)
        expect(hint).to_contain_text("same total as itemised page 2")
        expect(hint).to_contain_text("No charges were removed.")
        expect(page.get_by_label("Printed bill total")).to_have_value("")
        expect(page.get_by_role("group", name="Item 1", exact=True)).to_be_visible()
        page.get_by_label("Extracted bill text").fill("CHARGE SUMMARY\nTOTAL 20.00\nITEM 2 10.00 20.00")
        page.get_by_role("button", name="Prepare bill items").click()
        expect(hint).to_have_count(0)
        browser.close()


def test_missed_pdf_line_keeps_source_page_only_until_ocr_is_edited(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 880})
        results = iter(("FICTIONAL SERVICE 2 10.00 20.00", "FAKE MISSED CHARGE\nTOTAL 20"))
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": next(results)}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "two.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        prepare = page.get_by_role("button", name="Prepare bill items")
        prepare.click()
        page.get_by_text("2 other OCR lines to inspect").click()
        row = page.locator(".other-line").filter(has_text="FAKE MISSED CHARGE")
        expect(row.get_by_text("Read from page 2")).to_be_visible(timeout=3000)
        row.get_by_role("button", name="Add line 1 as item").click()
        second = page.get_by_role("group", name="Item 2", exact=True)
        expect(second.get_by_text("Read from page 2")).to_be_visible()
        expect(second.get_by_role("checkbox")).not_to_be_checked()
        expect(second.get_by_label("Quantity")).to_have_value("")
        second.get_by_role("button", name="View source page 2").click()
        expect(page.get_by_role("button", name="Review page 2")).to_have_attribute("aria-pressed", "true")

        page.get_by_label("Extracted bill text").fill("MANUAL HEADING\nFAKE EDITED CHARGE")
        prepare.click()
        page.get_by_text("2 other OCR lines to inspect").click()
        page.get_by_role("button", name="Add line 2 as item").click()
        expect(page.get_by_text("Read from page", exact=False)).to_have_count(0)
        browser.close()


def test_restore_original_pdf_text_without_resending_and_clear_with_bill(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 880})
        original = ["FAKE ITEM ONE 1 10.00 10.00", "FAKE ITEM TWO 1 20.00 20.00"]
        sent = []

        def reader(route):
            sent.append(route.request.url)
            route.fulfill(json={"text": original[len(sent) - 1]})

        page.route("**/api/v1/extractions", reader)
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "two.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        ocr = page.get_by_label("Extracted bill text")
        expect(ocr).to_have_value("\n\n".join(original))
        ocr.fill("")
        expect(ocr).to_be_visible(timeout=2500)
        expect(page.get_by_role("button", name="Prepare bill items")).to_be_disabled()
        restore = page.get_by_role("button", name="Restore original PDF reading")
        restore.click()
        expect(ocr).to_be_focused()
        expect(ocr).to_have_value("\n\n".join(original))
        assert len(sent) == 2
        page.get_by_role("button", name="Prepare bill items").click()
        item = page.get_by_role("group", name="Item 2", exact=True)
        expect(item.get_by_text("Read from page 2")).to_be_visible()
        ocr.fill("NEW TYPED TEXT")
        expect(restore).to_be_visible()
        page.get_by_role("button", name="Clear bill", exact=True).click()
        page.get_by_role("button", name="Clear this bill").click()
        expect(restore).to_have_count(0)
        expect(ocr).to_have_count(0)
        browser.close()


def test_printed_date_and_total_source_links_are_independent_and_clear_after_edit(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 880})
        results = iter(("INVOICE DATE: 04/12/2026\nFICTIONAL ITEM 2 10.00 20.00", "TOTAL 20.00"))
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": next(results)}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "date-and-total.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        prepare = page.get_by_role("button", name="Prepare bill items")
        prepare.click()
        date = page.get_by_label("Printed bill date", exact=True)
        total = page.get_by_label("Printed bill total", exact=True)
        expect(date).to_have_value("2026-12-04")
        expect(total).to_have_value("20.00")
        date_link = page.get_by_role("button", name="View printed date on page 1")
        total_link = page.get_by_role("button", name="View printed total on page 2")
        total_link.focus()
        page.keyboard.press("Enter")
        page_two = page.get_by_role("button", name="Review page 2")
        expect(page_two).to_have_attribute("aria-pressed", "true")
        expect(page_two).to_be_focused()
        back = page.get_by_role("button", name="Return to linked review field")
        page.keyboard.press("Tab")
        expect(back).to_be_focused()
        page.keyboard.press("Enter")
        expect(total_link).to_be_focused()
        expect(back).to_have_count(0)
        date_link.click()
        page_one = page.get_by_role("button", name="Review page 1")
        expect(page_one).to_have_attribute("aria-pressed", "true")
        expect(page_one).to_be_focused()
        back.click()
        expect(date_link).to_be_focused()
        confirm_date = page.get_by_label("I checked the printed date against the bill")
        confirm_total = page.get_by_label("I checked the printed total against the photo")
        confirm_date.check()
        confirm_total.check()
        date_link.click()  # already on page 1; still focus its control
        expect(page_one).to_be_focused()
        date.fill("2026-12-03")
        expect(date_link).to_have_count(0)
        back.click()
        expect(page.get_by_role("heading", name="Check every item against your photo")).to_be_focused()
        expect(confirm_date).not_to_be_checked()
        expect(total_link).to_be_visible()
        expect(confirm_total).to_be_checked()
        total.fill("21.00")
        expect(total_link).to_have_count(0)
        expect(confirm_total).not_to_be_checked()
        expect(page.get_by_text("OCR line: TOTAL 20.00")).to_have_count(0)
        edited = "INVOICE DATE: 04/12/2026\nMANUAL 1 20.00 20.00\nTOTAL 20"
        page.get_by_label("Extracted bill text").fill(edited)
        prepare.click()
        expect(date).to_have_value("2026-12-04")
        expect(total).to_have_value("20")
        expect(date_link).to_have_count(0)
        expect(total_link).to_have_count(0)
        browser.close()


def test_pdf_bill_adjustment_suggestions_link_to_same_total_page_and_abstain_on_edit(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 880})
        results = iter(("TEST ITEM 2 10.00 20.00\nTOTAL DISCOUNT 1.00", "TOTAL TAX 2.00\nGRAND TOTAL 22.00"))
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={"text": next(results)}))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo or PDF").set_input_files(
            {"name": "printed-adjustments.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
        )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        page.get_by_role("button", name="Page 2", exact=True).click()
        preview.click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        page.get_by_text("Add printed bill adjustments", exact=True).click()
        tax = page.get_by_label("Printed tax", exact=True)
        expect(tax).to_have_value("")
        expect(page.get_by_role("button", name="Use OCR discount amount")).to_have_count(0)
        source = page.get_by_role("button", name="View adjustment source page 2")
        source.click()
        expect(page.get_by_role("button", name="Review page 2")).to_have_attribute("aria-pressed", "true")
        page.get_by_role("button", name="Use OCR tax amount").click()
        expect(tax).to_have_value("2.00")
        expect(page.get_by_label("I checked these adjustments against the photo")).not_to_be_checked()
        page.get_by_label("Printed bill total", exact=True).fill("23.00")
        expect(source).to_have_count(0)
        expect(page.get_by_role("button", name="Use OCR tax amount")).to_have_count(0)
        expect(tax).to_have_value("2.00")
        browser.close()


@pytest.mark.parametrize("multi_page", [False, True])
def test_privacy_rejection_renews_consent_and_resumes_pdf(base_url, multi_page):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        attempts = []
        reject_at = 2 if multi_page else 1

        def reader(route):
            attempts.append(route.request.post_data_json)
            if len(attempts) == reject_at:
                route.fulfill(status=422, json={"error": {
                    "code": "no_bill_details", "message": "The reader did not find bill details.",
                }})
            else:
                label = "EARLIER ITEM" if len(attempts) < reject_at else "LATER ITEM"
                route.fulfill(json={"text": label + " 1 10.00 10.00"})

        page.route("**/api/v1/extractions", reader)
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        if multi_page:
            picker.set_input_files(
                {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
            )
        else:
            pixels = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
            picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": pixels})
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        if multi_page:
            page.get_by_role("button", name="Page 2", exact=True).click()
            preview.click()
        consent = page.get_by_role("checkbox")
        read = page.get_by_role("button", name="Read redacted bill")
        consent.check()
        read.click()
        expect(page.get_by_role("status").first).to_contain_text("The reader did not find bill details.")
        expect(consent).not_to_be_checked()
        expect(read).to_be_disabled()
        assert len(attempts) == reject_at
        consent.check()
        read.click()
        output = page.get_by_label("Extracted bill text")
        first_page = "EARLIER ITEM 1 10.00 10.00\n\n" if multi_page else ""
        expect(output).to_have_value(first_page + "LATER ITEM 1 10.00 10.00")
        assert len(attempts) == reject_at + 1
        browser.close()


@pytest.mark.parametrize("kind", ["photo", "pdf", "interrupted-pdf", "paused-pdf"])
def test_offline_or_paused_read_requires_fresh_consent(base_url, kind, monkeypatch):  # noqa: F811
    monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "0")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 800})
        sent = []

        def reader(route):
            sent.append(route.request.post_data_json)
            if kind == "interrupted-pdf" and len(sent) == 1:
                page.context.set_offline(True)
            if kind == "paused-pdf" and len(sent) == 1:
                monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "1")
            route.fulfill(json={"text": f"SYNTHETIC ITEM {len(sent)} 1 2.00 2.00"})

        page.route("**/api/v1/extractions", reader)
        page.goto(base_url + "/?screen=capture")
        picker = page.get_by_label("Choose bill photo or PDF")
        if kind == "photo":
            pixels = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
            picker.set_input_files({"name": "synthetic.png", "mimeType": "image/png", "buffer": pixels})
        else:
            picker.set_input_files(
                {"name": "synthetic.pdf", "mimeType": "application/pdf", "buffer": synthetic_pdf(2)}
            )
        preview = page.get_by_role("button", name="Preview exact image")
        expect(preview).to_be_enabled(timeout=15000)
        preview.click()
        if kind != "photo":
            page.get_by_role("button", name="Page 2", exact=True).click()
            preview.click()

        consent = page.get_by_role("checkbox")
        read = page.get_by_role("button", name="Read redacted bill")
        if kind in ("photo", "pdf"):
            page.context.set_offline(True)
        consent.check()
        read.click()
        notice = "Uploads are paused. Page 2 was not sent." if kind == "paused-pdf" else "You’re offline."
        expect(page.get_by_role("status").first).to_contain_text(notice)
        expect(consent).not_to_be_checked()
        retry = page.get_by_role("button", name="Retry reading")
        expect(retry).to_be_disabled()
        assert len(sent) == (1 if kind in ("interrupted-pdf", "paused-pdf") else 0)
        page.context.set_offline(False)
        monkeypatch.setenv("MEDIFAIR_UPLOADS_DISABLED", "0")
        expect(retry).to_be_disabled()
        consent.check()
        retry.click()
        expected = "SYNTHETIC ITEM 1 1 2.00 2.00"
        if kind != "photo":
            expected += "\n\nSYNTHETIC ITEM 2 1 2.00 2.00"
        expect(page.get_by_label("Extracted bill text")).to_have_value(expected)
        assert len(sent) == (1 if kind == "photo" else 2)
        assert all(item["consent"] and item["image"].startswith("data:image/jpeg;base64,") for item in sent)
        browser.close()
