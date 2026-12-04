"""Measure two cold local browser screens without OCR, credentials or bill data."""
import argparse
import json
import os
from statistics import median
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

MEASURE = """() => {
  const navigation = performance.getEntriesByType('navigation')[0];
  const resources = performance.getEntriesByType('resource');
  const firstPaint = performance.getEntriesByName('first-contentful-paint')[0];
  return {
    fcp_ms: Math.round(firstPaint.startTime),
    load_ms: Math.round(navigation.loadEventEnd),
    transferred_kib: Math.round((navigation.transferSize +
      resources.reduce((sum, resource) => sum + resource.transferSize, 0)) / 1024),
    requests: 1 + resources.length,
    eager_pdf_engine: resources.some(resource => resource.name.includes('/pdfjs-'))
  };
}"""


def cold_load(browser, url):
    context = browser.new_context(
        viewport={"width": 360, "height": 800},
        device_scale_factor=2,
        is_mobile=True,
        has_touch=True,
        service_workers="block",
    )
    try:
        page = context.new_page()
        session = context.new_cdp_session(page)
        session.send("Network.enable")
        session.send("Network.setCacheDisabled", {"cacheDisabled": True})
        session.send("Network.emulateNetworkConditions", {
            "offline": False,
            "latency": 150,
            "downloadThroughput": 200_000,
            "uploadThroughput": 93_750,
        })
        session.send("Emulation.setCPUThrottlingRate", {"rate": 4})
        page.goto(url, wait_until="load")
        page.locator("h1:visible").first.wait_for()
        page.wait_for_function("performance.getEntriesByName('first-contentful-paint').length > 0")
        return page.evaluate(MEASURE)
    finally:
        context.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--runs", type=int, default=5, choices=range(1, 21), metavar="1–20")
    args = parser.parse_args()
    origin = urlsplit(args.url)
    if (origin.scheme not in {"http", "https"} or origin.hostname not in {"127.0.0.1", "localhost", "::1"}
            or origin.username or origin.password or origin.path not in {"", "/"} or origin.query
            or origin.fragment):
        parser.error("--url must be a local HTTP(S) origin")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        try:
            report = {}
            for screen in ("landing", "capture"):
                runs = [cold_load(browser, f"{origin.scheme}://{origin.netloc}/?screen={screen}")
                        for _ in range(args.runs)]
                report[screen] = {"median_fcp_ms": median(run["fcp_ms"] for run in runs), "runs": runs}
            print(json.dumps({"chromium": browser.version, "screens": report}, indent=2))
        finally:
            browser.close()


if __name__ == "__main__":
    main()
