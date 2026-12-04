"""Deterministic arithmetic on confirmed entries; no inferred medicine matches."""

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StringConstraints

router = APIRouter()
Money = Annotated[Decimal, Field(ge=0, le=100000000, max_digits=11, decimal_places=2)]
SignedMoney = Annotated[Decimal, Field(ge=-100000000, le=100000000, max_digits=11, decimal_places=2)]
Quantity = Annotated[Decimal, Field(gt=0, le=100000, max_digits=9, decimal_places=3)]


def parse_printed_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError("Use a printed date in YYYY-MM-DD format")
    printed = date.fromisoformat(value)
    if printed.year < 1000:
        raise ValueError("Unsupported bill year")
    return printed


PrintedDate = Annotated[date, BeforeValidator(parse_printed_date)]


class BillLine(BaseModel):
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
    quantity: Quantity
    unit_price: Money
    amount: Money
    billing_unit: Literal["individual", "pack", "other"] | None = None
    confirmed: StrictBool = False


class PrintedAdjustments(BaseModel):
    model_config = ConfigDict(extra="forbid")
    discount: Money | None = None
    tax: Money | None = None
    other_charges: Money | None = None
    rounding: SignedMoney | None = None

    def applied(self) -> dict[str, Decimal]:
        values = self.model_dump(exclude_none=True)
        if "discount" in values:
            values["discount"] = -values["discount"]
        return values


class BillReview(BaseModel):
    lines: Annotated[list[BillLine], Field(min_length=1, max_length=100)]
    printed_total: Money | None = None
    total_confirmed: StrictBool = False
    adjustments: PrintedAdjustments | None = None
    adjustments_confirmed: StrictBool = False
    bill_date: PrintedDate | None = None
    date_confirmed: StrictBool = False


def money(value):
    rounded = value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return "0.00" if rounded.is_zero() else format(rounded, ".2f")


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
    if bill.bill_date is not None and not bill.date_confirmed:
        return JSONResponse(
            {"error": {
                "code": "unconfirmed_date", "message": "Confirm the printed date against the bill first."
            }},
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
    adjustments = bill.adjustments.applied() if bill.adjustments is not None else {}
    if adjustments and bill.printed_total is None:
        return JSONResponse(
            {"error": {
                "code": "adjustments_require_total",
                "message": "Enter and confirm the printed total to reconcile adjustments.",
            }},
            status_code=422,
        )
    if adjustments and not bill.adjustments_confirmed:
        return JSONResponse(
            {"error": {
                "code": "unconfirmed_adjustments",
                "message": "Confirm these printed adjustments against the photo first.",
            }},
            status_code=422,
        )
    item_total = sum((line.amount for line in bill.lines), Decimal(0))
    report = {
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
                **({"billing_unit": line.billing_unit} if line.billing_unit is not None else {}),
                "expected_amount": money(line.quantity * line.unit_price),
                "amount": money(line.amount),
                "difference": money(line.amount - Decimal(money(line.quantity * line.unit_price))),
            }
            for line in bill.lines
        ],
    }
    if bill.bill_date is not None:
        report["bill_date"] = bill.bill_date.isoformat()
    if adjustments and bill.printed_total is not None:
        reconciled = item_total + sum(adjustments.values(), Decimal(0))
        report.update(
            adjustments={name: money(amount) for name, amount in adjustments.items()},
            reconciled_total=money(reconciled),
            reconciled_difference=money(reconciled - bill.printed_total),
            total_comparison_scope=(
                "Confirmed item amounts and entered bill-level adjustments only. "
                "Unentered adjustments and tax rates are not inferred."
            ),
        )
    return report
