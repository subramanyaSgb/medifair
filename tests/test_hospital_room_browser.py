import os

from playwright.sync_api import expect, sync_playwright
from test_browser import base_url  # noqa: F401


def test_hospital_room_check_uses_confirmed_dates_without_uploading_a_bill(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 390, "height": 900})
        sent = []
        page.on("request", lambda request: sent.append(request.url))
        page.goto(base_url + "/?screen=capture")
        page.get_by_text("Compare hospital room days or nights", exact=True).click()
        section = page.get_by_role("group", name="Hospital room count")
        check = section.get_by_role("button", name="Compare room count")
        expect(check).to_be_disabled()
        section.get_by_label("Admission date").fill("2024-02-28")
        section.get_by_label("Discharge date").fill("2024-03-01")
        section.get_by_label("Charged room count").fill("3")
        section.get_by_label("Counting convention").select_option("nights")
        expect(check).to_be_disabled()
        section.get_by_label("I confirmed the dates, count and convention").check()
        check.click()
        expect(section.get_by_text("Calendar count: 2", exact=True)).to_be_visible()
        expect(section.get_by_text("Count difference: 1", exact=True)).to_be_visible()
        expect(section.get_by_text("not a billing determination", exact=False)).to_be_visible()
        section.get_by_label("Counting convention").select_option("inclusive_calendar_days")
        expect(check).to_be_disabled()
        expect(section.get_by_text("Calendar count: 2", exact=True)).to_have_count(0)
        section.get_by_label("I confirmed the dates, count and convention").check()
        check.click()
        expect(section.get_by_text("Calendar count: 3", exact=True)).to_be_visible()
        expect(section.get_by_text("Count difference: 0", exact=True)).to_be_visible()
        assert not any("/api/v1/extractions" in url for url in sent)
        browser.close()
