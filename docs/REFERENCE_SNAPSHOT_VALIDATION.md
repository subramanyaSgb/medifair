# Offline reference snapshot checks

`app.reference_validation.validate_snapshot` validates a local candidate CSV
and an accompanying manifest. It is not wired into the app, does not fetch or
publish anything, and does not mark even a structurally valid source as verified.

## Required manifest

Every field below is required; additional fields are rejected.

| Field | Contract |
|---|---|
| `dataset_id` | A short lowercase stable identifier (letters, digits, underscores, hyphens). |
| `source_url` | HTTPS provenance URL with a fully qualified host, no credentials. |
| `license`, `license_url` | Explicit candidate reuse terms and an HTTPS evidence URL, not a placeholder. |
| `effective_from`, `effective_to` | Inclusive ISO dates (`YYYY-MM-DD`); the requested comparison date must be within them. |
| `snapshot_at` | Acquisition time in UTC (`YYYY-MM-DDTHH:MM:SSZ`); not later than the supplied check time. |
| `sha256` | Lowercase hex SHA-256 of the exact original CSV bytes, including line endings. |
| `row_count` | Positive integer, excluding the header; up to 100,000 rows. |

Use a trusted, reviewed field allowlist and composite key for each dataset; do not
derive either from the candidate. The UTF-8 CSV header must contain exactly those
fields, each once; columns may appear in any order. The CSV must contain exactly
the declared number of rows, cannot exceed 8 MB, and may not repeat a key. Field
values must be nonempty, printable and trimmed. Domain validators supplied by
the caller return `True` for conforming values, otherwise `False`. For example,
an ID field can require an exact identifier pattern, and a money field can
require canonical decimal syntax and a domain-specific range.

Supply `as_of` as the date being evaluated and `checked_at` as a timezone-aware
datetime. If the candidate is not yet effective, has expired as of that date, or
fails any integrity check, `ReferenceValidationError` is raised. Errors can
identify the failing row number but do not include a cell's contents. The helper
has no side effects; a future caller must preserve any existing accepted
snapshot on failure.

## Evidence this does not establish

This checks shape and byte consistency, not authenticity, clinical suitability,
consistency with a government notification, legal entitlement to reuse, whether
a URL is reachable, field semantics, or dataset completeness. A hash declared by
the same source as the data is not independent authentication. Record written
permissions or independently verified licence coverage, effective notifications,
dataset-specific field/coverage rules, and applicable clinical review separately
before any future production use. This change does not enable matching, price
findings, official Kendra ingestion, refresh, SQLite publication, or a verified
source status.

Run `python -m pytest tests/test_reference_validation.py`. The test records and
hostnames are fictional, and the tests require no network.
