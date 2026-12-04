import sqlite3
from datetime import UTC, date, datetime
from hashlib import sha256

import pytest

from app.reference_snapshot import ReferenceSnapshotError, build_snapshot, open_snapshot
from app.reference_validation import ReferenceValidationError

PAYLOAD = (
    b'region,record_id,label\nz,100,Fictional Z\na,200,Fictional A2\na,100,"Fictional, A1"\n'
)
FIELDS = {"region": str.isalpha, "record_id": str.isdecimal, "label": str.isprintable}
WHEN = datetime(2026, 12, 4, 9, tzinfo=UTC)


def manifest(payload=PAYLOAD, **updates):
    return {
        "dataset_id": "test-fixture",
        "source_url": "https://data.example.invalid/origin",
        "license": "Fictional fixture terms",
        "license_url": "https://data.example.invalid/terms",
        "effective_from": "2026-12-01",
        "effective_to": "2026-12-31",
        "snapshot_at": "2026-12-03T09:15:00Z",
        "sha256": sha256(payload).hexdigest(),
        "row_count": 3,
        **updates,
    }


def build(path, payload=PAYLOAD, **updates):
    return build_snapshot(
        path, manifest(payload, **updates), payload,
        allowed_fields=FIELDS, key_fields=("region", "record_id"),
        as_of=date(2026, 12, 4), checked_at=WHEN,
    )


def test_reproducible_sorted_contents_and_read_only_entry_point(tmp_path):
    destination = tmp_path / "fixture #1?.sqlite"
    other = tmp_path / "copy.sqlite"
    integrity = build(destination)
    build(other)
    assert integrity.row_count == 3
    assert destination.read_bytes() == other.read_bytes()
    assert destination.stat().st_mode & 0o222 == 0
    with open_snapshot(destination) as connection:
        assert connection.execute("SELECT * FROM reference_rows ORDER BY region, record_id").fetchall() == [
            ("Fictional, A1", "100", "a"),
            ("Fictional A2", "200", "a"),
            ("Fictional Z", "100", "z"),
        ]
        provenance = dict(connection.execute("SELECT key, value FROM snapshot_metadata"))
        assert provenance["sha256"] == sha256(PAYLOAD).hexdigest()
        assert provenance["verification_status"] == "not_verified"
        assert provenance["snapshot_at"] == "2026-12-03T09:15:00Z"
        with pytest.raises(sqlite3.OperationalError, match="readonly"):
            connection.execute("DELETE FROM reference_rows")


def test_replacement_keeps_old_readers_pinned_and_refuses_invalid_or_stale_data(tmp_path):
    destination = tmp_path / "candidate.sqlite"
    build(destination)
    first = destination.read_bytes()
    with pytest.raises(ReferenceValidationError, match="SHA-256"):
        build(destination, sha256="0" * 64)
    assert destination.read_bytes() == first
    with pytest.raises(ReferenceSnapshotError, match="older"):
        build(destination, snapshot_at="2026-12-02T09:15:00Z")
    with pytest.raises(ReferenceSnapshotError, match="timestamp"):
        build(destination, PAYLOAD.replace(b"Fictional Z", b"Fictional revised"))
    assert destination.read_bytes() == first

    with open_snapshot(destination) as old:
        build(
            destination, PAYLOAD.replace(b"Fictional Z", b"Fictional revised"),
            snapshot_at="2026-12-04T08:15:00Z",
        )
        query = "SELECT label FROM reference_rows WHERE region='z'"
        assert old.execute(query).fetchone() == ("Fictional Z",)
        with open_snapshot(destination) as new:
            assert new.execute(query).fetchone() == ("Fictional revised",)
    assert set(tmp_path.iterdir()) == {destination}


def test_failure_during_atomic_install_cleans_stage_and_preserves_prior_bytes(tmp_path, monkeypatch):
    destination = tmp_path / "candidate.sqlite"
    build(destination)
    first = destination.read_bytes()

    def fail_replace(_staged, _destination):
        raise OSError("simulated atomic installation failure")

    monkeypatch.setattr("app.reference_snapshot.os.replace", fail_replace)
    with pytest.raises(ReferenceSnapshotError, match="install"):
        build(destination, snapshot_at="2026-12-04T08:15:00Z")
    assert destination.read_bytes() == first
    assert set(tmp_path.iterdir()) == {destination}


def test_unrelated_files_and_symlinks_are_not_replaced(tmp_path):
    unrelated = tmp_path / "notes.sqlite"
    unrelated.write_text("keep me", encoding="utf-8")
    with pytest.raises(ReferenceSnapshotError):
        build(unrelated)
    assert unrelated.read_text(encoding="utf-8") == "keep me"
    redirect = tmp_path / "alias.sqlite"
    redirect.symlink_to(unrelated)
    with pytest.raises(ReferenceSnapshotError, match="symbolic link"):
        build(redirect)
    assert redirect.is_symlink()
    assert unrelated.read_text(encoding="utf-8") == "keep me"
