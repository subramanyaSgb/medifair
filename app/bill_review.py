"""Deterministic arithmetic on confirmed entries; no inferred medicine matches."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, StrictBool, StringConstraints

router = APIRouter()
Money = Annotated[Decimal, Field(ge=0, le=100000000, max_digits=11, decimal_places=2)]
Quantity = Annotated[Decimal, Field(gt=0, le=100000, max_digits=9, decimal_places=3)]


class BillLine(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    quantity: Quantity
    unit_price: Money
    amount: Money
    confirmed: StrictBool = False


class BillReview(BaseModel):
    lines: Annotated[list[BillLine], Field(min_length=1, max_length=100)]
    printed_total: Money | None = None
    total_confirmed: StrictBool = False


def money(value):
    return format(value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), ".2f")


@router.post("/api/v1/bill-reviews")
def review_bill(bill: BillReview):
    if not all(line.confirmed for line in bill.lines):
        return JSONResponse(
            {
                "error": {
                    "code": "unconfirmed_lines",
                    "message": "Confirm every item against the photo first.",
                }
            },
            status_code=422,
        )
    if bill.printed_total is not None and not bill.total_confirmed:
        return JSONResponse(
            {"error": {
                "code": "unconfirmed_total",
                "message": "Confirm the printed total against the photo first.",
            }},
            status_code=422,
        )
    item_total = sum((line.amount for line in bill.lines), Decimal(0))
    return {
        "source": "User-confirmed bill entries",
        "checked_on": date.today().isoformat(),
        "reference_status": "unavailable",
        "scope": "Arithmetic only. Taxes, discounts and pack conversions are not inferred.",
        "total": money(item_total),
        "printed_total": money(bill.printed_total) if bill.printed_total is not None else None,
        "item_sum_difference": (
            money(item_total - bill.printed_total) if bill.printed_total is not None else None
        ),
        "total_comparison_scope": "Item sum only; taxes and discounts may explain a difference.",
        "lines": [
            {
                "description": line.description,
                "expected_amount": money(line.quantity * line.unit_price),
                "amount": money(line.amount),
                "difference": money(line.amount - Decimal(money(line.quantity * line.unit_price))),
            }
            for line in bill.lines
        ],
    }
