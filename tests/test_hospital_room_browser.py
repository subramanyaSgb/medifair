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


def test_room_count_keeps_confirmed_inputs_through_offline_and_unavailable_states(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800})
        sent = []

        def respond(route):
            sent.append(route.request.post_data_json)
            if len(sent) == 1:
                route.abort()
            elif len(sent) == 2:
                route.fulfill(status=503, json={"status": "unavailable"})
            elif len(sent) == 3:
                route.fulfill(json={"status": "compared"})
            else:
                route.continue_()

        page.route("**/api/v1/hospital-reviews/room-days", respond)
        page.goto(base_url + "/?screen=capture")
        page.get_by_text("Compare hospital room days or nights", exact=True).click()
        section = page.get_by_role("group", name="Hospital room count")
        section.get_by_label("Admission date").fill("2024-02-28")
        section.get_by_label("Discharge date").fill("2024-03-01")
        section.get_by_label("Charged room count").fill("3")
        section.get_by_label("Counting convention").select_option("nights")
        confirm = section.get_by_label("I confirmed the dates, count and convention")
        confirm.check()
        compare = section.get_by_role("button", name="Compare room count")
        alert = section.get_by_role("alert")

        page.context.set_offline(True)
        compare.click()
        expect(alert).to_contain_text("You’re offline.")
        assert not sent
        expect(confirm).to_be_checked()

        page.context.set_offline(False)
        compare.click()
        expect(alert).to_contain_text("Could not connect")
        expect(confirm).to_be_checked()
        for count in (2, 3):
            compare.click()
            expect(alert).to_contain_text("Room count is unavailable")
            expect(confirm).to_be_checked()
            expect(section.get_by_text("Calendar count:", exact=False)).to_have_count(0)
            assert len(sent) == count

        compare.click()
        expect(section.get_by_text("Calendar count: 2", exact=True)).to_be_visible()
        expect(alert).to_have_count(0)
        assert len(sent) == 4 and all(payload == sent[0] for payload in sent)
        browser.close()


def test_room_count_explains_invalid_entries_without_truncating_them(base_url):  # noqa: F811
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(channel=os.getenv("MEDIFAIR_BROWSER_CHANNEL"))
        page = browser.new_page(viewport={"width": 320, "height": 800})
        sent = []
        page.on("request", lambda request: sent.append(request.url)
                if "/api/v1/hospital-reviews/" in request.url else None)
        page.goto(base_url + "/?screen=capture")
        page.get_by_text("Compare hospital room days or nights", exact=True).click()
        section = page.get_by_role("group", name="Hospital room count")
        discharged = section.get_by_label("Discharge date")
        count = section.get_by_label("Charged room count")
        compare = section.get_by_role("button", name="Compare room count")
        confirm = section.get_by_label("I confirmed the dates, count and convention")
        section.get_by_label("Admission date").fill("2024-03-01")
        discharged.fill("2024-02-28")
        expect(discharged).to_have_attribute("aria-invalid", "true")
        expect(discharged).to_have_accessible_description("Discharge cannot be before admission.")
        discharged.fill("2024-03-02")
        expect(discharged).not_to_have_attribute("aria-invalid", "true")
        count.fill("10000000")
        expect(count).to_have_value("10000000")
        expect(count).to_have_attribute("aria-invalid", "true")
        expect(count).to_have_accessible_description(
            "Enter a whole number from 0 to 3652059."
        )
        section.get_by_label("Counting convention").select_option("nights")
        expect(confirm).to_be_disabled()
        expect(compare).to_be_disabled()
        assert not sent
        count.fill("1")
        expect(count).not_to_have_attribute("aria-invalid", "true")
        expect(confirm).to_be_enabled()
        expect(compare).to_be_disabled()
        confirm.check()
        compare.click()
        expect(section.get_by_text("Count difference: 0", exact=True)).to_be_visible()
        assert len(sent) == 1
        assert page.evaluate("document.body.scrollWidth") == 320
        browser.close()
