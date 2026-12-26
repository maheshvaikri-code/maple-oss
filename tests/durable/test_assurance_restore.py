"""Offline checks for the private PostgreSQL restore rehearsal."""

from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.durable.db import DurableError
from tools import durable_restore_drill as drill


@pytest.mark.parametrize("damage", ["change", "extra", "missing", "link", "empty_dir"])
def test_bad_backup_never_starts_server(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    (source / "data").write_bytes(b"abc")
    backup = tmp_path / "backup"
    shutil.copytree(source, backup)
    data = backup / "data"
    if damage == "change":
        data.write_bytes(b"abd")
    elif damage == "extra":
        (backup / "extra").touch()
    elif damage == "missing":
        data.rename(backup / "wrong")
    elif damage == "link":
        (backup / "link").symlink_to(data)
    else:
        (backup / "empty").mkdir()
    server = Mock()
    monkeypatch.setattr(drill, "_server", server)
    with pytest.raises(RuntimeError, match="backup"):
        with drill._verified_server(
            backup, tmp_path / "target", drill._manifest(source)
        ):
            pytest.fail("opened damaged backup")
    server.assert_not_called()


def test_restore_copy_verified_again_before_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    backup, target = tmp_path / "backup", tmp_path / "target"
    backup.mkdir()
    (backup / "data").write_bytes(b"abc")
    copy = shutil.copytree

    def damage(src: Path, dst: Path) -> None:
        copy(src, dst)
        (dst / "data").write_bytes(b"abd")

    server = Mock()
    monkeypatch.setattr(drill.shutil, "copytree", damage)
    monkeypatch.setattr(drill, "_server", server)
    with pytest.raises(RuntimeError, match="backup"):
        with drill._verified_server(backup, target, drill._manifest(backup)):
            pytest.fail("opened damaged restore")
    server.assert_not_called()


def test_reference_replaced_after_capture(tmp_path: Path) -> None:
    path = tmp_path / "inventory"
    pin = hashlib.sha256(b"original").hexdigest()
    path.write_bytes(b"replacement")
    db = Mock()
    with pytest.raises(DurableError, match="UNTRUSTED_EVIDENCE"):
        drill._check_workspace(db, path, pin, {})
    db.connect.assert_not_called()


def test_changed_inventory_blocks_receipt_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "inventory"
    path.write_bytes(b"reference")
    monkeypatch.setattr(drill, "compare", Mock(return_value=("tasks",)))
    db = Mock()
    with pytest.raises(RuntimeError, match="inventory"):
        drill._check_workspace(db, path, "pin", {})
    db.connect.assert_not_called()


@pytest.mark.parametrize("actual", [{}, {"key": "wrong"}, {"key": "id", "extra": "id"}])
def test_missing_changed_or_extra_receipts_block_recovery(
    actual: dict[str, str],
) -> None:
    db = Mock()
    db.connect().cursor().fetchone.return_value = (actual, len(actual))
    with pytest.raises(RuntimeError, match="receipt mismatch"):
        drill._reconcile(db, {"key": "id"})
