"""FR-50 / FR-60: reconcile only user-confirmed, bill-level adjustments."""
import base64
import os

from fastapi.testclient import TestClient
from playwright.sync_api import expect, sync_playwright
from test_browser import base_url as base_url

from app.main import app

CLIENT = TestClient(app)
LINE = {"description": "TEST ITEM", "quantity": "2", "unit_price": "10.00",
        "amount": "20.00", "confirmed": True}
ADJUSTMENTS = {"discount": "2.15", "tax": "1.03", "other_charges": "2.04", "rounding": "-0.02"}


def test_api_reconciles_explicit_adjustments_and_preserves_raw_item_sum():
    result = CLIENT.post("/api/v1/bill-reviews", json={
        "lines": [LINE], "printed_total": "20.90", "total_confirmed": True,
        "adjustments": ADJUSTMENTS, "adjustments_confirmed": True,
    })
    assert result.status_code == 200
    report = result.json()
    assert report["total"] == "20.00"
    assert report["item_sum_difference"] == "-0.90"
    assert report["reconciled_total"] == "20.90"
    assert report["reconciled_difference"] == "0.00"
    assert report["adjustments"] == {"discount": "-2.15", "tax": "1.03",
                                     "other_charges": "2.04", "rounding": "-0.02"}
    assert "not inferred" in report["total_comparison_scope"]


def test_api_adjustments_require_a_separate_check_and_printed_total():
    payload = {"lines": [LINE], "printed_total": "20", "total_confirmed": True,
               "adjustments": {"tax": "1.00"}}
    response = CLIENT.post("/api/v1/bill-reviews", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unconfirmed_adjustments"
    payload.update(printed_total=None, adjustments_confirmed=True)
    response = CLIENT.post("/api/v1/bill-reviews", json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "adjustments_require_total"


def test_api_validates_sign_precision_and_keeps_item_only_response():
    payload = {"lines": [LINE], "printed_total": "19", "total_confirmed": True}
    no_adjustments = CLIENT.post("/api/v1/bill-reviews", json=payload).json()
    assert no_adjustments["item_sum_difference"] == "1.00"
    assert "adjustments" not in no_adjustments
    assert "reconciled_total" not in no_adjustments
    for invalid in ({"discount": "-1"}, {"tax": "-1"}, {"rounding": "0.005"}, {"refund": "1"}):
        response = CLIENT.post("/api/v1/bill-reviews", json={
            **payload, "adjustments": invalid, "adjustments_confirmed": True,
        })
        assert response.status_code == 422


def test_reconciliation_updates_report_and_invalidates_on_adjustment_edit(base_url, tmp_path):
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 360, "height": 900})
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": "TEST ITEM 2 10.00 20.00\nTOTAL 19.00\nDISCOUNT 1.00",
            "requires_review": True,
        }))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("2 other OCR lines to inspect", exact=True).click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        page.get_by_text("Add printed bill adjustments", exact=True).click(timeout=1500)
        discount = page.get_by_label("Printed discount", exact=True)
        expect(discount).to_have_value("")
        discount.fill("1.00")
        check = page.get_by_role("button", name="Check confirmed items")
        expect(check).to_be_disabled()
        adjustment_confirmation = page.get_by_label("I checked these adjustments against the photo")
        adjustment_confirmation.check()
        check.click()
        expect(page.get_by_text("Reconciled total: ₹19.00")).to_be_visible()
        expect(page.get_by_text("Reconciled total minus printed total: ₹0.00")).to_be_visible()
        with page.expect_download() as download:
            page.get_by_role("button", name="Download printable report").click()
        assert page.evaluate("document.body.scrollWidth") == 360
        report = tmp_path / "report.html"
        download.value.save_as(report)
        content = report.read_text(encoding="utf-8")
        assert "Reconciled total: ₹19.00" in content
        assert "Discount: ₹-1.00" in content
        discount.fill("2.00")
        expect(adjustment_confirmation).not_to_be_checked()
        expect(check).to_be_disabled()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_have_count(0)
        page.get_by_label("Printed bill total", exact=True).clear()
        expect(discount).to_have_count(0)
        expect(check).to_be_enabled()
        check.click()
        expect(page.get_by_role("heading", name="Bill arithmetic")).to_be_visible()
        expect(page.get_by_text("Reconciled total:", exact=False)).to_have_count(0)
        browser.close()


def test_ocr_adjustment_suggestions_stay_optional_and_unconfirmed(base_url):
    image = base64.b64decode(
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    )
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 900})
        sent = []
        def review(route):
            sent.append(route.request.post_data_json)
            route.continue_()

        page.route("**/api/v1/bill-reviews", review)
        page.route("**/api/v1/extractions", lambda route: route.fulfill(json={
            "text": ("TEST ITEM 2 10.00 20.00\nTOTAL TAX: ₹2.00\nTOTAL DISCOUNT 1.00"
                     "\nROUND OFF -0.01\nTOTAL 20.99"),
            "requires_review": True,
        }))
        page.goto(base_url + "/?screen=capture")
        page.get_by_label("Choose bill photo").set_input_files(
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": image}
        )
        page.get_by_role("button", name="Preview exact image").click()
        page.get_by_role("checkbox").check()
        page.get_by_role("button", name="Read redacted bill").click()
        page.get_by_role("button", name="Prepare bill items").click()
        page.get_by_label("I checked this item against the photo").check()
        page.get_by_label("I checked the printed total against the photo").check()
        page.get_by_text("4 other OCR lines to inspect", exact=True).click()
        page.get_by_label("I checked the other OCR lines for missed items").check()
        page.get_by_text("Add printed bill adjustments", exact=True).click()
        tax = page.get_by_label("Printed tax", exact=True)
        discount = page.get_by_label("Printed discount", exact=True)
        expect(tax).to_have_value("")
        expect(discount).to_have_value("")
        page.get_by_role("button", name="Use OCR tax amount").click()
        page.get_by_role("button", name="Use OCR discount amount").click()
        page.get_by_role("button", name="Use OCR rounding amount").click()
        expect(page.get_by_label("Printed rounding", exact=True)).to_have_value("-0.01")
        expect(tax).to_have_value("2.00")
        expect(discount).to_have_value("1.00")
        check = page.get_by_role("button", name="Check confirmed items")
        confirm = page.get_by_label("I checked these adjustments against the photo")
        expect(confirm).not_to_be_checked()
        expect(check).to_be_disabled()
        assert not sent
        confirm.check()
        check.click()
        expect(page.get_by_text("Reconciled total minus printed total: ₹0.00")).to_be_visible()
        assert sent[0]["adjustments"] == {"discount": "1.00", "tax": "2.00", "rounding": "-0.01"}
        assert sent[0]["adjustments_confirmed"] is True
        tax.fill("3.00")
        expect(confirm).not_to_be_checked()
        expect(check).to_be_disabled()
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()
