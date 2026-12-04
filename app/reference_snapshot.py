"""Build local read-only SQLite candidates; never activate them in MediFair."""
import csv
import io
import json
import os
import sqlite3
import stat
import tempfile
from collections.abc import Callable, Iterator, Mapping
from contextlib import closing, contextmanager
from dataclasses import asdict
from datetime import UTC, date, datetime
from pathlib import Path

from app.reference_validation import SnapshotIntegrity, validate_snapshot

APPLICATION_ID = 0x4D465253  # MFRS: MediFair Reference Snapshot
SCHEMA_VERSION = 1


class ReferenceSnapshotError(ValueError):
    """The local candidate cannot be built, opened or installed safely."""


def _read_only_connection(path: Path) -> sqlite3.Connection:
    return sqlite3.connect(path.absolute().as_uri() + "?mode=ro&immutable=1", uri=True)


@contextmanager
def open_snapshot(path: Path) -> Iterator[sqlite3.Connection]:
    """Open a local candidate with no writable SQLite handle or startup side effects."""
    try:
        if path.is_symlink() or not path.is_file():
            raise ReferenceSnapshotError("Reference snapshot must be a regular file, not a symbolic link.")
        connection = _read_only_connection(path)
    except (OSError, sqlite3.Error):
        raise ReferenceSnapshotError("Cannot access the local reference snapshot.") from None
    with closing(connection):
        try:
            identity = connection.execute("PRAGMA application_id").fetchone()[0]
            version = connection.execute("PRAGMA user_version").fetchone()[0]
        except sqlite3.Error:
            raise ReferenceSnapshotError("Cannot identify the local reference snapshot.") from None
        if identity != APPLICATION_ID or version != SCHEMA_VERSION:
            raise ReferenceSnapshotError("File is not a supported MediFair reference snapshot.")
        yield connection


def _sql_identifier(column: str) -> str:
    return '"' + column.replace('"', '""') + '"'


def _store_rows(
    path: Path,
    integrity: SnapshotIntegrity,
    payload: bytes,
    columns: tuple[str, ...],
    key_fields: tuple[str, ...],
) -> None:
    # The exact immutable payload was already validated, including this header,
    # every cell and composite-key uniqueness. Insert in canonical key order.
    rows = csv.DictReader(io.StringIO(payload.decode("utf-8"), newline=""), strict=True)
    ordered = sorted(rows, key=lambda row: tuple(row[field] for field in key_fields))
    fields_sql = ", ".join(f"{_sql_identifier(field)} TEXT NOT NULL" for field in columns)
    key_sql = ", ".join(map(_sql_identifier, key_fields))
    placeholders = ", ".join("?" for _ in columns)
    metadata = {field: str(value) for field, value in asdict(integrity).items()}
    metadata.update(
        columns=json.dumps(columns, separators=(",", ":")),
        key_fields=json.dumps(key_fields, separators=(",", ":")),
        snapshot_at=integrity.snapshot_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        verification_status="not_verified",
    )

    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA journal_mode=DELETE")
        connection.execute("PRAGMA synchronous=FULL")
        connection.execute(f"PRAGMA application_id={APPLICATION_ID}")
        connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        with connection:
            connection.execute(
                "CREATE TABLE snapshot_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL) WITHOUT ROWID"
            )
            connection.execute(
                f"CREATE TABLE reference_rows ({fields_sql}, PRIMARY KEY ({key_sql})) WITHOUT ROWID"
            )
            connection.executemany("INSERT INTO snapshot_metadata VALUES (?, ?)", sorted(metadata.items()))
            connection.executemany(
                f"INSERT INTO reference_rows VALUES ({placeholders})",
                (tuple(record[field] for field in columns) for record in ordered),
            )
        if (
            connection.execute("PRAGMA integrity_check").fetchall() != [("ok",)]
            or connection.execute("SELECT COUNT(*) FROM reference_rows").fetchone() != (integrity.row_count,)
        ):
            raise ReferenceSnapshotError("Staged SQLite snapshot failed integrity checks.")


def _check_replacement(destination: Path, candidate: SnapshotIntegrity) -> None:
    if destination.is_symlink():
        raise ReferenceSnapshotError("Refusing to replace a symbolic link.")
    if not destination.exists():
        return
    try:
        with open_snapshot(destination) as previous:
            metadata = dict(previous.execute("SELECT key, value FROM snapshot_metadata"))
        previous_date = datetime.fromisoformat(metadata["snapshot_at"])
        if previous_date.utcoffset() is None or metadata["verification_status"] != "not_verified":
            raise ValueError
        if metadata["dataset_id"] != candidate.dataset_id:
            raise ReferenceSnapshotError("Destination belongs to a different dataset.")
        if previous_date > candidate.snapshot_at:
            raise ReferenceSnapshotError("Refusing to replace the snapshot with an older acquisition.")
        if previous_date == candidate.snapshot_at and metadata["sha256"] != candidate.sha256:
            raise ReferenceSnapshotError("Different CSV contents share the previous acquisition timestamp.")
    except ReferenceSnapshotError:
        raise
    except (ValueError, KeyError, sqlite3.Error):
        raise ReferenceSnapshotError("Cannot read the previous snapshot metadata.") from None


def build_snapshot(
    destination: Path,
    manifest: Mapping[str, object],
    payload: bytes,
    *,
    allowed_fields: Mapping[str, Callable[[str], bool]],
    key_fields: tuple[str, ...],
    as_of: date,
    checked_at: datetime,
) -> SnapshotIntegrity:
    """Validate and atomically replace a local staging artifact, not production data."""
    integrity = validate_snapshot(
        manifest, payload, allowed_fields=allowed_fields, key_fields=key_fields,
        as_of=as_of, checked_at=checked_at,
    )
    destination = destination.absolute()
    staged = None
    try:
        _check_replacement(destination, integrity)
        descriptor, name = tempfile.mkstemp(
            dir=destination.parent, prefix=".medifair-reference-", suffix=".sqlite.tmp",
        )
        staged = Path(name)
        os.close(descriptor)
        _store_rows(staged, integrity, payload, tuple(sorted(allowed_fields)), key_fields)
        with open_snapshot(staged) as connection:
            if connection.execute(
                "SELECT value FROM snapshot_metadata WHERE key='sha256'"
            ).fetchone() != (integrity.sha256,):
                raise ReferenceSnapshotError("Staged snapshot provenance could not be verified.")
        staged.chmod(stat.S_IRUSR)
        with staged.open("rb") as file:
            os.fsync(file.fileno())
        # The only operation that changes the destination. Same directory keeps
        # the rename on one filesystem. A successful rename is the commit point.
        os.replace(staged, destination)
    except (OSError, sqlite3.Error):
        raise ReferenceSnapshotError("Could not build or atomically install the local snapshot.") from None
    finally:
        if staged is not None:
            staged.unlink(missing_ok=True)
    return integrity
