from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def sample(sample_id):
    response = client.get(f"/api/v1/samples/{sample_id}")
    assert response.status_code == 200
    return response.json()


def analyze(sample_id, bill):
    return client.post(f"/api/v1/analyses/{sample_id}", json=bill)


def confirm(bill):
    for line in bill["lines"]:
        line["confirmed"] = True
    return bill


def test_sample_catalog_and_health():
    response = client.get("/api/v1/samples")
    assert len(response.json()) == 3
    assert client.get("/healthz").json()["uploads_enabled"] is False


def test_review_required():
    response = analyze("pharmacy", sample("pharmacy")["bill"])
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "unconfirmed_lines"


@pytest.mark.parametrize(
    ("sample_id", "rule_ids"),
    [
        ("pharmacy", {"MRP-001", "JA-001"}),
        ("cut-strip", {"MRP-002"}),
        ("hospital", {"ARITH-001", "DUP-001"}),
    ],
)
def test_confirmed_sample_has_expected_findings(sample_id, rule_ids):
    bill = confirm(sample(sample_id)["bill"])
    response = analyze(sample_id, bill)
    assert response.status_code == 200
    findings = response.json()["findings"]
    assert {item["rule_id"] for item in findings} == rule_ids
    assert all(item["source_name"] and item["snapshot_date"] and item["caveat"] for item in findings)


def test_price_tolerance_includes_exact_boundary_and_requires_match():
    bill = confirm(sample("pharmacy")["bill"])
    bill["printed_total"] = None
    line = bill["lines"][0]
    line["quantity"], line["amount"], line["printed_mrp"] = 1, 101.5, 100
    assert "MRP-001" not in {x["rule_id"] for x in analyze("pharmacy", bill).json()["findings"]}
    line["amount"] = 101.51
    assert "MRP-001" in {x["rule_id"] for x in analyze("pharmacy", bill).json()["findings"]}
    line["description"] = "Unknown product"
    report = analyze("pharmacy", bill).json()
    assert report["unmatched"] == [1]
    assert all(item["line_no"] != 1 for item in report["findings"])


def test_letter_is_built_from_rechecked_data():
    bill = confirm(sample("pharmacy")["bill"])
    response = client.post("/api/v1/letters/pharmacy", json=bill)
    assert response.status_code == 200
    assert "corrected bill and refund" in response.json()["letter"]
    assert "JA-001" not in response.json()["letter"]
    unconfirmed = deepcopy(bill)
    unconfirmed["lines"][0]["confirmed"] = False
    assert client.post("/api/v1/letters/pharmacy", json=unconfirmed).status_code == 422
