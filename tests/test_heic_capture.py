import base64
import os
from pathlib import Path

from playwright.sync_api import sync_playwright
from test_browser import base_url  # noqa: F401


def test_real_heic_is_decoded_locally_or_explains_converter_fallback(base_url):  # noqa: F811
    fixture = Path(__file__).parent / "fixtures" / "synthetic_bill.heic"
    # Fixture is an original synthetic 240×320 bill with no private fields or real transactions.
    encoded = base64.b64encode(fixture.read_bytes()).decode()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page()
        page.goto(base_url + "/?screen=capture")
        requests = []
        page.on("request", lambda request: requests.append((request.method, request.url)))
        decoded = page.evaluate(
            """async encoded => {
                const {decodeHeicImage, isHeicHeader} = await import('/assets/heic-intake.mjs');
                const bytes = Uint8Array.from(atob(encoded), character => character.charCodeAt(0));
                if (!isHeicHeader(bytes)) return {error:'Synthetic HEIC header rejected'};
                const file = new File([bytes], 'synthetic.heic', {type:'application/octet-stream'});
                try {
                  const canvas = await decodeHeicImage(file);
                  const pixel = canvas.getContext('2d').getImageData(0,0,1,1).data[0];
                  return {width:canvas.width,height:canvas.height,pixel};
                } catch(error) { return {error:error.message}; }
            }""",
            encoded,
        )
        if "error" in decoded:
            # Linux Chromium does not support Apple HEIC without a native codec.
            assert "this browser" in decoded["error"]
            assert "JPEG or PNG" in decoded["error"]
        else:
            assert (decoded["width"], decoded["height"]) == (240, 320)
            assert decoded["pixel"] >= 245
        assert all(
            method == "GET" and url.startswith((base_url, "blob:")) and "/api/" not in url
            for method, url in requests
        )
        browser.close()
