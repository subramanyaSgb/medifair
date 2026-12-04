"""Check fractional quantities at the exact half-paise boundary."""
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.parametrize(("quantity", "expected", "difference"), [
    ("0.004", "0.00", "0.00"),
    ("0.005", "0.01", "-0.01"),
    ("0.006", "0.01", "-0.01"),
])
def test_round_half_up_to_paise_and_normalize_signed_zero(quantity, expected, difference):
    with TestClient(app) as client:
        result = client.post("/api/v1/bill-reviews", json={
            "lines": [
                {"description": "Fictional item", "quantity": quantity,
                 "unit_price": "1.00", "amount": "-0.00", "confirmed": True},
            ],
            "printed_total": "-0.00", "total_confirmed": True,
            "adjustments": {"rounding": "-0.00"}, "adjustments_confirmed": True,
        })
    assert result.status_code == 200
    report = result.json()
    assert report["lines"][0]["expected_amount"] == expected
    assert report["lines"][0]["difference"] == difference
    assert report["lines"][0]["amount"] == report["printed_total"] == "0.00"
    assert report["adjustments"]["rounding"] == "0.00"
    assert report["reconciled_difference"] == "0.00"
    assert report["reference_status"] == "unavailable"
