"""Cold restore boundaries and real PostgreSQL recovery."""

import os
from pathlib import Path

import pytest

from tools import _enterprise_restore as drill


def test_backup_changes_rejected_before_copy(tmp_path: Path) -> None:
    backup = tmp_path / "backup"
    backup.mkdir()
    data = backup / "data"
    data.write_bytes(b"abc")
    manifest = drill._manifest(backup)
    data.write_bytes(b"abd")
    destination = tmp_path / "destination"
    with pytest.raises(drill._Mismatch):
        drill._copy(backup, destination, manifest)
    assert not destination.exists()


def test_links_and_excess_data_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    data = tmp_path / "data"
    data.write_bytes(b"abc")
    link = tmp_path / "link"
    if os.name == "posix":
        link.symlink_to(data)
    else:
        link.hardlink_to(data)
    with pytest.raises(RuntimeError, match="entry"):
        drill._manifest(tmp_path)
    link.unlink()
    monkeypatch.setattr(drill, "_BYTE_LIMIT", 2)
    with pytest.raises(RuntimeError, match="limit"):
        drill._manifest(tmp_path)


def test_error_output_private_and_cleanup(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    roots = []

    def fail(source: Path) -> None:
        roots.append(source.parent)
        raise RuntimeError("private marker")

    monkeypatch.setattr(drill, "_initialize", fail)
    assert drill.main() == 1
    if drill._SUPPORTED:
        assert len(roots) == 1 and not roots[0].exists()
    else:
        assert not roots
    out, err = capsys.readouterr()
    assert out == "" and err == "Recovery verification failed.\n"


def test_unsupported_host_refuses_before_creating_storage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*args: object, **kwargs: object) -> None:
        pytest.fail("created a directory on an unsupported host")

    monkeypatch.setattr(drill, "_SUPPORTED", False)
    monkeypatch.setattr(drill.tempfile, "TemporaryDirectory", forbidden)
    with pytest.raises(RuntimeError, match="requires POSIX"):
        drill.exercise()


@pytest.mark.skipif(
    os.environ.get("MAPLE_TEST_POSTGRES") != "1", reason="requires PostgreSQL 17"
)
def test_real_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PGHOST", "/not-a-server")
    monkeypatch.setenv("MAPLE_PG_USER", "ignored")
    report = drill.exercise()
    assert report["recovered_rows"] == 3
    assert report["writes_verified"] == 1
    assert report["tamper_refusals"] == 1
    assert isinstance(report["recovery_ns"], int) and report["recovery_ns"] > 0


@pytest.mark.skipif(
    os.environ.get("MAPLE_TEST_POSTGRES") != "1", reason="requires PostgreSQL 17"
)
def test_changed_value_fails_even_with_matching_count(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maple.durable.db import Database

    roots: list[Path] = []
    original = drill._verify

    def change_one(db: Database, expected: tuple[tuple[str, int], ...]) -> None:
        assert db.unix_sock
        data = Path(db.unix_sock).parent
        if data.name == "restored":
            roots.append(data.parent)
            with db._transaction() as cur:
                cur.execute(
                    "UPDATE maple_v1.capacity SET max_active=19 WHERE workspace='alpha'"
                )
        original(db, expected)

    monkeypatch.setattr(drill, "_verify", change_one)
    with pytest.raises(RuntimeError, match="capacity mismatch"):
        drill.exercise()
    assert len(roots) == 1 and not roots[0].exists()
