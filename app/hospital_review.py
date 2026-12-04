"""Room-count arithmetic only; no hospital pricing or billing policy decisions."""
import json
import re
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, field_validator

router = APIRouter()
MAX_BODY_BYTES = 4096
DATE_PATTERN = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")
Count = Annotated[int, Field(strict=True, ge=0, le=date.max.toordinal())]
Convention = Literal["nights", "inclusive_calendar_days"]
SCOPE = (
    "Calendar arithmetic only, not a billing determination. Partial days, room transfers, "
    "and hospital charging policies are not assessed."
)
ASSUMPTIONS = {
    "nights": "Discharge date minus admission date. A same-day stay counts as zero nights.",
    "inclusive_calendar_days": (
        "Counts both admission and discharge dates. A same-day stay counts as one day."
    ),
}


class RoomDayInputs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    admission_date: date | None = None
    discharge_date: date | None = None
    charged_count: Count | None = None
    convention: Convention | None = None
    confirmed: StrictBool = False

    @field_validator("admission_date", "discharge_date", mode="before")
    @classmethod
    def parse_calendar_date(cls, value):
        if value is None:
            return None
        if not isinstance(value, str) or DATE_PATTERN.fullmatch(value) is None:
            raise ValueError("A calendar date must use YYYY-MM-DD.")
        return date.fromisoformat(value)


def compare_room_days(inputs: RoomDayInputs, *, checked_on: date) -> dict[str, str | int]:
    """Use only confirmed dates, quantity, and the convention selected by the user."""
    admitted, discharged = inputs.admission_date, inputs.discharge_date
    charged, convention = inputs.charged_count, inputs.convention
    if admitted is None or discharged is None or charged is None or convention is None:
        return {"status": "not_assessed", "reason": "missing_inputs", "scope": SCOPE}
    if not inputs.confirmed:
        return {"status": "not_assessed", "reason": "unconfirmed", "scope": SCOPE}
    if discharged < admitted:
        return {"status": "not_assessed", "reason": "invalid_date_order", "scope": SCOPE}
    elapsed_dates = (discharged - admitted).days
    expected_count = elapsed_dates + (1 if convention == "inclusive_calendar_days" else 0)
    return {
        "status": "compared",
        "source": "User-confirmed dates and quantity",
        "checked_on": checked_on.isoformat(),
        "convention": convention,
        "assumption": ASSUMPTIONS[convention],
        "charged_count": charged,
        "expected_count": expected_count,
        "difference": charged - expected_count,
        "scope": SCOPE,
    }


def _unique_object(entries: list[tuple[str, object]]) -> dict[str, object]:
    obj: dict[str, object] = {}
    for key, value in entries:
        if key in obj:
            raise ValueError("Duplicate input field.")
        obj[key] = value
    return obj


def _response(content, status: int = 200) -> JSONResponse:
    return JSONResponse(content, status_code=status, headers={"Cache-Control": "no-store"})


@router.post("/api/v1/hospital-reviews/room-days")
async def review_room_days(request: Request) -> JSONResponse:
    # Parse a bounded body here so parser/validation errors cannot echo private data.
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > MAX_BODY_BYTES:
            return _response({"error": {"code": "room_day_input_too_large"}}, 413)
        data.extend(chunk)
    try:
        inputs = RoomDayInputs.model_validate(json.loads(data, object_pairs_hook=_unique_object))
    except (ValueError, RecursionError):
        return _response({"error": {
            "code": "invalid_room_day_inputs",
            "message": "Supply calendar dates, a whole charged quantity, and a supported count convention.",
        }}, 422)
    return _response(compare_room_days(inputs, checked_on=datetime.now(UTC).date()))
