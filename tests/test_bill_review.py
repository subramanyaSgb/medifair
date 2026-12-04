from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_review_requires_every_line_confirmed():
    response = client.post(
        "/api/v1/bill-reviews",
        json={
            "lines": [
                {
                    "description": "TEST ITEM",
                    "quantity": "2",
                    "unit_price": "10.25",
                    "amount": "20.50",
                    "confirmed": False,
                }
            ]
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unconfirmed_lines"


def test_review_uses_decimal_arithmetic_and_abstains_on_reference_prices():
    response = client.post(
        "/api/v1/bill-reviews",
        json={
            "lines": [
                {
                    "description": "TEST ITEM",
                    "quantity": "3",
                    "unit_price": "0.10",
                    "amount": "0.30",
                    "confirmed": True,
                },
                {
                    "description": "OTHER ITEM",
                    "quantity": "2",
                    "unit_price": "10.25",
                    "amount": "21.00",
                    "confirmed": True,
                },
            ]
        },
    )
    assert response.status_code == 200
    result = response.json()
    assert result["lines"][0]["expected_amount"] == "0.30"
    assert result["lines"][0]["difference"] == "0.00"
    assert result["lines"][1]["difference"] == "0.50"
    assert result["reference_status"] == "unavailable"
    assert result["source"] == "User-confirmed bill entries"
    assert response.headers["cache-control"] == "no-store"


def test_review_rejects_invalid_amounts():
    for amount in ["NaN", "-1", "Infinity", "1.001"]:
        response = client.post(
            "/api/v1/bill-reviews",
            json={
                "lines": [
                    {
                        "description": "TEST ITEM",
                        "quantity": "1",
                        "unit_price": "1",
                        "amount": amount,
                        "confirmed": True,
                    }
                ]
            },
        )
        assert response.status_code == 422


def test_printed_total_requires_confirmation_and_uses_decimal_arithmetic():
    bill = {
        "lines": [{
            "description": "TEST ITEM", "quantity": "2", "unit_price": "10.00",
            "amount": "20.00", "confirmed": True,
        }],
        "printed_total": "21.00",
        "total_confirmed": False,
    }
    unconfirmed = client.post("/api/v1/bill-reviews", json=bill)
    assert unconfirmed.status_code == 422
    assert unconfirmed.json()["error"]["code"] == "unconfirmed_total"
    bill["total_confirmed"] = True
    response = client.post("/api/v1/bill-reviews", json=bill)
    assert response.status_code == 200
    assert response.json()["printed_total"] == "21.00"
    assert response.json()["item_sum_difference"] == "-1.00"
    assert response.json()["total_comparison_scope"] == (
        "Item sum only; taxes and discounts may explain a difference."
    )


def test_release_metadata():
    result = client.get("/healthz").json()
    assert result["version"] == "0.2.76"
    assert result["price_references_verified"] is False


def test_optional_bill_date_must_be_real_and_explicitly_confirmed():
    bill = {"lines": [{
        "description": "TEST ITEM", "quantity": "1", "unit_price": "10.00",
        "amount": "10.00", "confirmed": True,
    }]}
    assert "bill_date" not in client.post("/api/v1/bill-reviews", json=bill).json()
    for value in ["2025-02-29", "31/03/2026", 1774915200, "2026-03-31T00:00:00", "0999-01-01"]:
        invalid = client.post(
            "/api/v1/bill-reviews", json={**bill, "bill_date": value, "date_confirmed": True}
        )
        assert invalid.status_code == 422

    unconfirmed = client.post("/api/v1/bill-reviews", json={**bill, "bill_date": "2024-02-29"})
    assert unconfirmed.status_code == 422
    assert unconfirmed.json()["error"]["code"] == "unconfirmed_date"

    confirmed = client.post(
        "/api/v1/bill-reviews", json={**bill, "bill_date": "2024-02-29", "date_confirmed": True}
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["bill_date"] == "2024-02-29"
    assert confirmed.json()["reference_status"] == "unavailable"


def test_billing_unit_is_explicit_and_never_changes_arithmetic_or_reference_status():
    line = {"description": "FICTIONAL", "quantity": "2", "unit_price": "10",
            "amount": "20", "confirmed": True}

    def request(row):
        return client.post("/api/v1/bill-reviews", json={"lines": [row]})

    assert request(line).json()["lines"][0].get("billing_unit") is None
    for unit in ("individual", "pack", "other"):
        result = request({**line, "billing_unit": unit})
        assert result.status_code == 200
        assert result.json()["lines"][0]["billing_unit"] == unit
        assert result.json()["total"] == "20.00"
        assert result.json()["reference_status"] == "unavailable"
    assert request({**line, "billing_unit": "guessed"}).status_code == 422
    assert request({**line, "billing_unit": "pack", "confirmed": False}).status_code == 422
