import os

from playwright.sync_api import sync_playwright
from test_browser import base_url as base_url

FIXTURE = {
    "source": "User-confirmed bill entries",
    "checked_on": "2026-12-04",
    "bill_date": "2026-12-02",
    "total": "250.00",
    "printed_total": "246.50",
    "item_sum_difference": "3.50",
    "adjustments": {"discount": "-4.00", "rounding": "0.50", "not_reviewed": "PRIVATE RAW"},
    "reconciled_total": "246.50",
    "reconciled_difference": "0.00",
    "raw_ocr": "PRIVATE RAW OCR TEXT",
    "photo": "PRIVATE RAW BILL IMAGE",
}


def test_pdf_builds_multiple_pages_without_sending_or_drawing_raw_data(base_url, tmp_path):
    fixture = {
        **FIXTURE,
        "lines": [
            {"description": ("ಪರೀಕ್ಷಾ ಔಷಧಿ / परीक्षण दवा / " if index % 2 else "Long synthetic item ")
             + "ABCD" * 65, "expected_amount": "10.00", "amount": "10.00", "difference": "0.00",
             "raw": "PRIVATE RAW ROW", "photoCrop": "PRIVATE RAW CROP"}
            for index in range(1, 26)
        ],
    }
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.goto(base_url)
        page.add_script_tag(url=base_url + "/assets/arithmetic-pdf.js")
        requests = []
        page.on("request", lambda request: requests.append(request.url))
        with page.expect_download() as download:
            result = page.evaluate(
                """async (report) => {
                  const text = [];
                  const previous = CanvasRenderingContext2D.prototype.fillText;
                  CanvasRenderingContext2D.prototype.fillText = function (value, ...args) {
                    text.push(String(value));
                    return previous.call(this, value, ...args);
                  };
                  try {
                    const pdf = await MediFairArithmeticPdf.create(report);
                    const url = URL.createObjectURL(pdf);
                    const link = document.createElement('a');
                    link.href = url;
                    link.download = 'synthetic-multipage.pdf';
                    link.click();
                    setTimeout(() => URL.revokeObjectURL(url), 1000);
                    return {type: pdf.type, text};
                  } finally {
                    CanvasRenderingContext2D.prototype.fillText = previous;
                  }
                }""",
                fixture,
            )
        assert result["type"] == "application/pdf"
        path = tmp_path / download.value.suggested_filename
        download.value.save_as(path)
        data = path.read_bytes()
        assert data.startswith(b"%PDF-1.4")
        assert data.rstrip().endswith(b"%%EOF")
        assert data.count(b"/Type /Page ") > 1
        assert b"/Subtype /Image" in data
        assert "Reconciled total" in " ".join(result["text"])
        assert "Confirmed bill date: 2026-12-02" in result["text"]
        assert "ಪರೀಕ್ಷಾ ಔಷಧಿ / परीक्षण दवा" in " ".join(result["text"])
        assert "PRIVATE RAW" not in " ".join(result["text"])
        assert not requests
        browser.close()


def test_pdf_refuses_missing_line_totals_or_partial_adjustments(base_url):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.goto(base_url)
        page.add_script_tag(url=base_url + "/assets/arithmetic-pdf.js")
        should_reject = """async (report) => {
          try { await MediFairArithmeticPdf.create(report); return false; }
          catch (error) { return error instanceof TypeError; }
        }"""
        assert page.evaluate(should_reject, {**FIXTURE, "lines": [{"description": "Only OCR"}]})
        incomplete = {
            **FIXTURE, "reconciled_difference": None,
            "lines": [{"description": "Synthetic", "expected_amount": "10.00", "amount": "10.00",
                       "difference": "0.00"}],
        }
        assert page.evaluate(should_reject, incomplete)
        browser.close()
