from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.framework import create_app
from app.hospital_review import router

APPLICATION = create_app(title="Hospital room check test")
APPLICATION.include_router(router)
CLIENT = TestClient(APPLICATION)
PATH = "/api/v1/hospital-reviews/room-days"
PAYLOAD = {
    "admission_date": "2024-02-28",
    "discharge_date": "2024-03-01",
    "charged_count": 3,
    "convention": "nights",
    "confirmed": True,
}


@pytest.mark.parametrize(("convention", "expected", "difference"), [
    ("nights", 2, 1),
    ("inclusive_calendar_days", 3, 0),
])
def test_selected_convention_counts_leap_day_without_billing_claim(convention, expected, difference):
    response = CLIENT.post(PATH, json={**PAYLOAD, "convention": convention})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    report = response.json()
    assert report["status"] == "compared"
    assert report["convention"] == convention
    assert report["expected_count"] == expected
    assert report["difference"] == difference
    assert "not a billing determination" in report["scope"]
    assert report["source"] == "User-confirmed dates and quantity"
    assert date.fromisoformat(report["checked_on"])
    assert "2024-02-28" not in response.text


@pytest.mark.parametrize(("convention", "expected"), [("nights", 0), ("inclusive_calendar_days", 1)])
def test_same_day_discharge_and_zero_count(convention, expected):
    payload = {**PAYLOAD, "discharge_date": PAYLOAD["admission_date"], "charged_count": 0,
               "convention": convention}
    result = CLIENT.post(PATH, json=payload).json()
    assert result["status"] == "compared"
    assert result["expected_count"] == expected
    assert result["difference"] == -expected


@pytest.mark.parametrize(("updates", "reason"), [
    ({"charged_count": None}, "missing_inputs"),
    ({"admission_date": None}, "missing_inputs"),
    ({"convention": None}, "missing_inputs"),
    ({"confirmed": False}, "unconfirmed"),
    ({"discharge_date": "2024-02-27"}, "invalid_date_order"),
])
def test_incomplete_inputs_and_invalid_date_order_are_not_assessed(updates, reason):
    response = CLIENT.post(PATH, json={**PAYLOAD, **updates})
    assert response.status_code == 200
    report = response.json()
    assert report["status"] == "not_assessed"
    assert report["reason"] == reason
    assert "difference" not in report


@pytest.mark.parametrize("updates", [
    {"admission_date": "2026-02-29"},
    {"admission_date": "20240228"},
    {"admission_date": "2024-02-28T00:00:00"},
    {"charged_count": "3"},
    {"charged_count": -1},
    {"charged_count": 2.5},
    {"charged_count": True},
    {"convention": "guess_from_quantity"},
    {"confirmed": "true"},
    {"patient_name": "DO NOT ECHO FIXTURE PERSON"},
])
def test_malformed_or_out_of_scope_inputs_are_rejected_without_echoes(updates):
    response = CLIENT.post(PATH, json={**PAYLOAD, **updates})
    assert response.status_code == 422
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["error"]["code"] == "invalid_room_day_inputs"
    assert not any(str(value) in response.text for value in updates.values())


def test_duplicate_fields_and_oversized_payload_are_rejected():
    duplicate = CLIENT.post(PATH, content=b'{"confirmed": false, "confirmed": true}')
    assert duplicate.status_code == 422
    assert CLIENT.post(PATH, content=b"x" * 4097).status_code == 413
