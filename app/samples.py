from collections import Counter
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[Decimal, Field(ge=0, le=1_000_000, decimal_places=2)]
Positive = Annotated[int, Field(gt=0, le=10_000)]
Section = Literal["medicine", "room", "other"]
CENT = Decimal("0.01")

DEMO_SOURCE = {
    "source_name": "MediFair synthetic fixtures",
    "notification_no": "DEMO-v1",
    "effective_from": "2026-01-01",
    "snapshot_date": "2026-11-29",
    "description": "Fictional sample bills and reference prices created for this demo.",
    "license": "Apache-2.0",
}

SAMPLES = {
    "pharmacy": {
        "title": "Monthly pharmacy bill",
        "summary": "Review a printed price and compare a fictional lower-priced option.",
        "bill": {
            "bill_date": "2026-11-24",
            "state": "Karnataka",
            "printed_total": 209,
            "lines": [
                {"description": "Sample Relief 500 mg tablet", "quantity": 1,
                 "amount": 120, "printed_mrp": 100, "pack_size": 10, "section": "medicine"},
                {"description": "Sample Daily 5 mg tablet", "quantity": 1,
                 "amount": 89, "printed_mrp": 89, "pack_size": 15, "section": "medicine"},
            ],
        },
    },
    "cut-strip": {
        "title": "Cut strip purchase",
        "summary": "Compare the price for four loose tablets with the price for a full strip.",
        "bill": {
            "bill_date": "2026-11-25",
            "state": "Karnataka",
            "printed_total": 32,
            "lines": [
                {"description": "Sample Relief 500 mg tablet", "quantity": 4, "amount": 32,
                 "printed_mrp": 60, "pack_size": 10, "loose": True, "section": "medicine"},
            ],
        },
    },
    "hospital": {
        "title": "Hospital bill",
        "summary": "Check a repeated room charge and a total that does not reconcile.",
        "bill": {
            "bill_date": "2026-11-26",
            "state": "Karnataka",
            "printed_total": 5400,
            "lines": [
                {"description": "Room charge", "quantity": 1, "amount": 2500,
                 "service_date": "2026-11-25", "section": "room"},
                {"description": "Room charge", "quantity": 1, "amount": 2500,
                 "service_date": "2026-11-25", "section": "room"},
                {"description": "Sample dressing pack", "quantity": 1, "amount": 250,
                 "section": "other"},
            ],
        },
    },
}


class ReviewLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
    quantity: Positive
    amount: Money
    printed_mrp: Money | None = None
    pack_size: Positive | None = None
    loose: bool = False
    section: Section = "medicine"
    service_date: date | None = None
    confirmed: bool = False


class ReviewBill(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bill_date: date
    state: Annotated[str, Field(max_length=64)]
    printed_total: Money | None = None
    lines: Annotated[list[ReviewLine], Field(min_length=1, max_length=50)]


def currency(value: Decimal) -> str:
    return f"₹{value.quantize(CENT, rounding=ROUND_HALF_UP):,.2f}"


def finding(rule_id, category, line, title, detail, caveat):
    return {
        **DEMO_SOURCE,
        "rule_id": rule_id,
        "category": category,
        "line_no": line,
        "title": title,
        "detail": detail,
        "caveat": caveat,
    }


def evaluate(sample_id: str, bill: ReviewBill) -> dict:
    findings = []
    unmatched = []
    savings = Decimal(0)
    medicine_names = {
        line["description"].casefold()
        for line in SAMPLES[sample_id]["bill"]["lines"]
        if line["section"] == "medicine"
    }
    room_charges = Counter()
    for number, line in enumerate(bill.lines, start=1):
        if line.section == "room" and line.service_date:
            key = (line.description.strip().casefold(), line.service_date, line.quantity, line.amount)
            room_charges[key] += 1
            if room_charges[key] == 2:
                findings.append(finding(
                    "DUP-001", "Transparency gap", number, "Repeated room charge",
                    f"Two room lines show {currency(line.amount)} on {line.service_date}.",
                    "Ask the billing desk whether both rows describe the same stay charge.",
                ))
        if line.section != "medicine":
            continue
        description = line.description.strip().casefold()
        if description not in medicine_names:
            unmatched.append(number)
            continue
        if line.printed_mrp and (not line.loose or line.pack_size):
            divisor = (line.pack_size or 1) if line.loose else 1
            allowed = line.printed_mrp * line.quantity / divisor
            if line.amount > allowed * Decimal("1.01") + Decimal("0.50"):
                rule_id = "MRP-002" if line.loose else "MRP-001"
                findings.append(finding(
                    rule_id, "Rule breach", number, "Possible discrepancy",
                    f"{line.description} was entered at {currency(line.amount)}. "
                    f"The sample printed price for that quantity is {currency(allowed)}.",
                    "Confirm the pack size, whether the quantity counts tablets or packs, "
                    "and the price printed on the pack.",
                ))
        if (sample_id == "pharmacy" and description == "sample daily 5 mg tablet"
                and line.pack_size and bill.bill_date >= date(2026, 1, 1)):
            units = line.quantity if line.loose else line.quantity * line.pack_size
            reference_amount = Decimal(2) * units
            if line.amount > reference_amount:
                savings += line.amount - reference_amount
                findings.append(finding(
                    "JA-001", "Legal, but you can pay less", number, "Same-composition example",
                    f"Paid {currency(line.amount)} for {units} tablets. Fictional product "
                    f"MF-DEMO-01 costs {currency(reference_amount)} for that quantity.",
                    "This illustrates a price comparison with fictional data. Discuss any medicine "
                    "change with your doctor. Kendra stock is not guaranteed.",
                ))
    calculated_total = sum((line.amount for line in bill.lines), start=Decimal(0))
    if bill.printed_total is not None and abs(calculated_total - bill.printed_total) > Decimal(1):
        findings.insert(0, finding(
            "ARITH-001", "Transparency gap", None, "Totals do not reconcile",
            f"The reviewed lines add to {currency(calculated_total)}. The entered bill total is "
            f"{currency(bill.printed_total)}.",
            "Check if tax, a discount, rounding or a missing line explains the difference.",
        ))
    return {"findings": findings, "unmatched": unmatched, "estimated_savings": str(savings)}


def build_letter(bill: ReviewBill, findings: list[dict]) -> str:
    paragraphs = [
        "To the billing team,",
        (f"I am writing to ask for clarification about the bill dated {bill.bill_date}. "
         "I may have misunderstood the bill and would appreciate an itemised explanation."),
    ]
    for category, heading in [
        ("Rule breach", "Price clarification and refund request"),
        ("Transparency gap", "Request for documents"),
    ]:
        details = [item["detail"] for item in findings if item["category"] == category]
        if not details:
            continue
        if category == "Rule breach":
            details.append(
                "If an error is confirmed, please issue a corrected bill and refund the difference."
            )
        else:
            details.append("Please send an itemised breakdown and supporting records for these charges.")
        paragraphs += [heading, "\n".join(details)]
    return "\n\n".join(paragraphs + ["Thank you,", "[Your name]"])
