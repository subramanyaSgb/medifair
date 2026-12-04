# Build an offline SQLite reference candidate

This helper implements the local snapshot infrastructure in the reference-data
checklist. It is not imported by the application and cannot switch on price
comparison, refresh jobs, or reference ingestion. **A candidate is not a
verified dataset**. The builder always stamps `not_verified`.

## Local entry points

- `build_snapshot(destination, manifest, payload, allowed_fields=..., key_fields=..., as_of=..., checked_at=...)`
  accepts the exact bytes of a UTF-8 CSV. Use the independently reviewed field
  schema and key for that dataset, not definitions copied from the source.
  See [manifest format and validator](REFERENCE_SNAPSHOT_VALIDATION.md).
- `with open_snapshot(destination) as connection:` opens the local artifact in
  SQLite read-only mode. Use `ORDER BY` when consuming ordered rows.
  `snapshot_metadata` contains provenance, original CSV SHA-256, count and the
  columns/key. `reference_rows` contains validated text values. Domain dates,
  prices and measurement units still need reviewed schemas and policy.

The builder validates before staging. It orders columns by field name and
inserts records by their declared composite key. With the same input bytes,
schema, and SQLite build, reruns produce identical local output. The original
CSV digest is retained, so differently ordered input bytes have different
provenance even if their ordered rows are the same.

Build only into a trusted working directory with one writer. A unique temporary
file in the destination directory is checked for SQL integrity, provenance and
row count before it is set owner-readable only and flushed. One same-directory
rename installs the file atomically; failure before that rename leaves any
previous file unchanged. Read-only handles opened before the rename keep the
old snapshot; new handles see the replacement. The builder refuses an unrelated
destination, a destination symlink, a different dataset ID, a rollback to an
older acquisition timestamp, or contradictory bytes at the same timestamp.
These safeguards are not a signature, concurrent-publisher lock, or
power-loss recovery protocol.

Run `python -m pytest tests/test_reference_snapshot.py tests/test_reference_validation.py`.
These tests use fictional records and need no network. Do not populate or
publish a production database until data permissions, completeness and licence
checks, exact-matching rules, and applicable clinical review are separately
approved.
