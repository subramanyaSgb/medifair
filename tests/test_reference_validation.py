from datetime import UTC, date, datetime
from hashlib import sha256

import pytest

from app.reference_validation import ReferenceValidationError, validate_snapshot

PAYLOAD = b"record_id,label\n123,Fictional record A\n456,Fictional record B\n"
FIELDS = {"record_id": str.isascii, "label": lambda value: len(value) < 61}
TODAY = datetime(2026, 12, 3, 12, tzinfo=UTC)


def manifest(payload=PAYLOAD, **changes):
    return {
        "dataset_id": "offline-demo-fixture",
        "source_url": "https://example.invalid/reference",
        "license": "Example explicit terms for fictional fixture",
        "license_url": "https://example.invalid/terms",
        "effective_from": "2026-12-01",
        "effective_to": "2026-12-31",
        "snapshot_at": "2026-12-03T09:00:00Z",
        "sha256": sha256(payload).hexdigest(),
        "row_count": 2,
        **changes,
    }


def check(metadata=None, payload=PAYLOAD, as_of=date(2026, 12, 3)):
    return validate_snapshot(
        manifest() if metadata is None else metadata, payload, allowed_fields=FIELDS,
        key_fields=("record_id",), as_of=as_of, checked_at=TODAY,
    )


def test_valid_rows_accept_shape_only_not_license_or_authority():
    result = check()
    assert result.row_count == 2
    assert result.sha256 == sha256(PAYLOAD).hexdigest()
    assert result.effective_to == date(2026, 12, 31)
    assert not hasattr(result, "approved")
    assert not hasattr(result, "verified")
    assert not hasattr(result, "rows")


@pytest.mark.parametrize(("changes", "message"), [
    ({"source_url": "http://example.invalid/data"}, "source_url"),
    ({"source_url": "https://user:pw@example.invalid/data"}, "source_url"),
    ({"source_url": "https:///data"}, "source_url"),
    ({"license": " "}, "license"),
    ({"license": "pending"}, "license"),
    ({"license_url": "file:///private"}, "license_url"),
    ({"effective_from": "2026-02-30"}, "effective_from"),
    ({"effective_from": "2026-12-31", "effective_to": "2026-12-28"}, "effective range"),
    ({"snapshot_at": "2026-12-03T09:00:00"}, "snapshot_at"),
    ({"snapshot_at": "2026-12-04T09:00:00Z"}, "snapshot is future"),
    ({"sha256": "0" * 64}, "SHA-256 does not match"),
    ({"row_count": 3}, "row count"),
    ({"row_count": True}, "row_count"),
    ({"unreviewed": True}, "manifest fields"),
])
def test_invalid_manifest(changes, message):
    with pytest.raises(ReferenceValidationError, match=message):
        check(manifest(**changes))


def test_effective_dates_are_inclusive_and_enforced():
    assert check(as_of=date(2026, 12, 1)).row_count == 2
    assert check(as_of=date(2026, 12, 31)).row_count == 2
    with pytest.raises(ReferenceValidationError, match="not yet effective"):
        check(as_of=date(2026, 11, 30))
    with pytest.raises(ReferenceValidationError, match="expired"):
        check(as_of=date(2027, 1, 1))


@pytest.mark.parametrize(("payload", "message"), [
    (b"record_id,label,contact\n123,Record,abc\n456,Record,abc\n", "CSV fields"),
    (b"record_id,record_id\n123,Record\n456,Other\n", "CSV fields"),
    (b"record_id,label\n123,Record,extra\n456,Other\n", "column count"),
    (b"record_id,label\n123,Record\n\n456,Other\n", "column count"),
    (b"record_id,label\n123,Record\n123,Other\n", "duplicate row key"),
    (b"record_id,label\n123,Record\n456, \n", "field value"),
    ("record_id,label\n①,Record\n456,Other\n".encode(), "field value"),
    (b"record_id,label\n123,Record\n456,\xff\n", "UTF-8"),
    (b'record_id,label\n123,"Unfinished\n456,Other\n', "Malformed CSV"),
])
def test_invalid_csv(payload, message):
    with pytest.raises(ReferenceValidationError, match=message):
        check(manifest(payload), payload)
