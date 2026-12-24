"""Only the live identity drill needs an isolated PostgreSQL 17 toolchain."""

import os
import tempfile
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.durable import DurableError
from tools import durable_identity_drill as drill


def test_unavailable_is_not_credential_rejection() -> None:
    db = Mock()
    db.connect.side_effect = DurableError("DATABASE_UNAVAILABLE")
    with pytest.raises(RuntimeError, match="authentication"):
        drill._reject_login(db, "28P01")


def test_pid_file_blocks_promotion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(drill, "_command", Mock())
    (tmp_path / "postmaster.pid").touch()
    writer = Mock()
    with pytest.raises(RuntimeError, match="former writer still present"):
        drill._fence(tmp_path, writer)
    writer.submit.assert_not_called()


def test_unsafe_replication_path_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    from contextlib import nullcontext

    seed = Mock()
    monkeypatch.setattr(drill, "_seed", seed)
    monkeypatch.setattr(
        tempfile, "TemporaryDirectory", lambda **kw: nullcontext("/path'")
    )
    with pytest.raises(RuntimeError, match="TMPDIR"):
        drill.main()
    seed.assert_not_called()


@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="opt in to temporary PostgreSQL clusters",
)
def test_rotation_and_promotion(capsys: pytest.CaptureFixture[str]) -> None:
    drill.main()
    assert capsys.readouterr().out.splitlines() == [
        "active write denied and session terminated",
        "former writer stopped and admission refused",
        "promoted peer verified both receipts and replacement login",
    ]
