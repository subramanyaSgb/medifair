"""Offline integrity and shape checks only; neither approval nor publication."""
import csv
import hmac
import io
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from hashlib import sha256
from urllib.parse import urlsplit

MAX_SNAPSHOT_BYTES = 8_000_000
MAX_ROWS = 100_000
MAX_FIELD_LENGTH = 2_048
MANIFEST_FIELDS = frozenset({
    "dataset_id", "source_url", "license", "license_url", "effective_from",
    "effective_to", "snapshot_at", "sha256", "row_count",
})
FIELD_NAME = re.compile(r"[a-z][a-z0-9_]{0,63}")
DATASET_ID = re.compile(r"[a-z][a-z0-9_-]{0,63}")
HOST = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", re.IGNORECASE)
UNKNOWN_LICENSE = frozenset({
    "unknown", "pending", "not verified", "unverified", "none", "tbd", "n/a", "all rights reserved",
})


class ReferenceValidationError(ValueError):
    """Reject the candidate. The caller should keep any existing snapshot unchanged."""


@dataclass(frozen=True, slots=True)
class SnapshotIntegrity:
    """Records checked metadata and payload integrity, not permission or accuracy."""

    dataset_id: str
    source_url: str
    license: str
    license_url: str
    effective_from: date
    effective_to: date
    snapshot_at: datetime
    sha256: str
    row_count: int


def _plain(value: str) -> bool:
    return bool(value.strip()) and all(character.isprintable() for character in value)


def _string(manifest: Mapping[str, object], field: str, limit: int) -> str:
    value = manifest[field]
    if not isinstance(value, str) or len(value) > limit or value != value.strip() or not _plain(value):
        raise ReferenceValidationError(f"Invalid manifest {field}.")
    return value


def _url(manifest: Mapping[str, object], field: str) -> str:
    value = _string(manifest, field, MAX_FIELD_LENGTH)
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname
        valid = (
            parsed.scheme == "https" and hostname is not None and "." in hostname
            and all(HOST.fullmatch(label) for label in hostname.split("."))
            and parsed.username is None and parsed.password is None
            and (parsed.port is None or parsed.port > 0)
            and not re.search(r"[\s\\]", value)
        )
    except ValueError:
        valid = False
    if not valid:
        raise ReferenceValidationError(f"Invalid HTTPS {field}.")
    return value


def _date(manifest: Mapping[str, object], field: str) -> date:
    value = _string(manifest, field, 10)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value, flags=re.ASCII):
        raise ReferenceValidationError(f"Invalid ISO date in {field}.")
    try:
        return date.fromisoformat(value)
    except ValueError:
        raise ReferenceValidationError(f"Invalid ISO date in {field}.") from None


def _snapshot_timestamp(manifest: Mapping[str, object]) -> datetime:
    value = _string(manifest, "snapshot_at", 20)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value, flags=re.ASCII):
        raise ReferenceValidationError("Invalid UTC ISO timestamp in snapshot_at.")
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        raise ReferenceValidationError("Invalid UTC ISO timestamp in snapshot_at.") from None


def _parse_rows(
    payload: bytes,
    allowed_fields: Mapping[str, Callable[[str], bool]],
    key_fields: tuple[str, ...],
    expected_count: int,
) -> None:
    try:
        text = payload.decode("utf-8")
    except UnicodeDecodeError:
        raise ReferenceValidationError("CSV must be UTF-8.") from None
    records = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(records, [])
        if len(header) != len(allowed_fields) or set(header) != allowed_fields.keys():
            raise ReferenceValidationError("CSV fields must match the required allowlist exactly.")
        key_indices = [header.index(key) for key in key_fields]
        seen = set()
        count = 0
        for count, row in enumerate(records, start=1):
            if count > expected_count:
                raise ReferenceValidationError("CSV row count does not match the manifest.")
            if len(row) != len(header):
                raise ReferenceValidationError(f"Invalid CSV column count in data row {count}.")
            for name, value in zip(header, row, strict=True):
                if (
                    len(value) > MAX_FIELD_LENGTH or value != value.strip() or not _plain(value)
                    or allowed_fields[name](value) is not True
                ):
                    raise ReferenceValidationError(f"Invalid CSV field value in data row {count}.")
            key = tuple(row[index] for index in key_indices)
            if key in seen:
                raise ReferenceValidationError(f"CSV has a duplicate row key in data row {count}.")
            seen.add(key)
        if count != expected_count:
            raise ReferenceValidationError("CSV row count does not match the manifest.")
    except csv.Error:
        raise ReferenceValidationError("Malformed CSV.") from None


def validate_snapshot(
    manifest: Mapping[str, object],
    payload: bytes,
    *,
    allowed_fields: Mapping[str, Callable[[str], bool]],
    key_fields: tuple[str, ...],
    as_of: date,
    checked_at: datetime,
) -> SnapshotIntegrity:
    """Validate a local CSV/manifest pair without fetching, storing, approving or importing it."""
    if not isinstance(manifest, Mapping) or manifest.keys() != MANIFEST_FIELDS:
        raise ReferenceValidationError("Unexpected or missing manifest fields.")
    if (
        not isinstance(allowed_fields, Mapping) or not allowed_fields or not key_fields
        or len(set(key_fields)) != len(key_fields)
        or not set(key_fields) <= allowed_fields.keys()
        or any(
            not isinstance(name, str) or not FIELD_NAME.fullmatch(name) or not callable(check)
            for name, check in allowed_fields.items()
        )
    ):
        raise ReferenceValidationError("Invalid trusted CSV field allowlist or key definition.")
    if type(as_of) is not date or not isinstance(checked_at, datetime) or checked_at.utcoffset() is None:
        raise ReferenceValidationError("Supply a date and a timezone-aware check timestamp.")
    effective_from, effective_to = (_date(manifest, field) for field in ("effective_from", "effective_to"))
    if effective_from > effective_to:
        raise ReferenceValidationError("Invalid effective range: start is after end.")
    if as_of < effective_from:
        raise ReferenceValidationError("Snapshot is not yet effective as of the requested date.")
    if as_of > effective_to:
        raise ReferenceValidationError("Snapshot is expired as of the requested date.")
    snapshot_at = _snapshot_timestamp(manifest)
    if snapshot_at > checked_at.astimezone(UTC):
        raise ReferenceValidationError("The snapshot is future-dated.")
    dataset_id = _string(manifest, "dataset_id", 64)
    if not DATASET_ID.fullmatch(dataset_id):
        raise ReferenceValidationError("Invalid manifest dataset_id.")
    source_url = _url(manifest, "source_url")
    license_url = _url(manifest, "license_url")
    license_name = _string(manifest, "license", 256)
    if license_name.casefold() in UNKNOWN_LICENSE:
        raise ReferenceValidationError("Supply explicit candidate license terms, not a placeholder.")
    declared_hash = _string(manifest, "sha256", 64)
    if not re.fullmatch(r"[a-f0-9]{64}", declared_hash):
        raise ReferenceValidationError("Invalid lowercase SHA-256 digest.")
    row_count = manifest["row_count"]
    if type(row_count) is not int or not 1 <= row_count <= MAX_ROWS:
        raise ReferenceValidationError("Invalid manifest row_count.")
    if not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_SNAPSHOT_BYTES:
        raise ReferenceValidationError("Invalid CSV payload size.")
    actual_hash = sha256(payload).hexdigest()
    if not hmac.compare_digest(declared_hash, actual_hash):
        raise ReferenceValidationError("CSV SHA-256 does not match the manifest.")
    _parse_rows(payload, allowed_fields, key_fields, row_count)
    return SnapshotIntegrity(
        dataset_id, source_url, license_name, license_url,
        effective_from, effective_to, snapshot_at, actual_hash, row_count,
    )
