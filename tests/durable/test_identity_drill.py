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


def _failed_login(error: Exception) -> Mock:
    db = Mock()
    failure = DurableError("DATABASE_UNAVAILABLE")
    failure.__context__ = error
    db.connect.side_effect = failure
    return db


@pytest.mark.parametrize("state", ["28000", "28P01"])
@pytest.mark.parametrize("masked", [False, True])
def test_login_requires_exact_refusal_even_after_broken_pipe(
    state: str, masked: bool
) -> None:
    dbapi = pytest.importorskip("pg8000.dbapi")
    error = dbapi.DatabaseError({"C": state})
    if masked:
        pipe = BrokenPipeError()
        pipe.__context__ = error
        error = dbapi.InterfaceError("network error")
        error.__cause__ = pipe

    db = _failed_login(error)
    drill._reject_login(db, state)
    db.connect.assert_called_once_with()
    wrong_state = "28000" if state == "28P01" else "28P01"
    with pytest.raises(RuntimeError, match="authentication"):
        drill._reject_login(_failed_login(error), wrong_state)


def test_login_rejects_unrelated_network_and_non_driver_errors() -> None:
    dbapi = pytest.importorskip("pg8000.dbapi")
    reset = ConnectionResetError()
    reset.__context__ = dbapi.DatabaseError({"C": "28000"})
    for cause in (BrokenPipeError(), reset):
        error = dbapi.InterfaceError("network error")
        error.__cause__ = cause
        with pytest.raises(RuntimeError, match="authentication"):
            drill._reject_login(_failed_login(error), "28000")
    with pytest.raises(RuntimeError, match="authentication"):
        drill._reject_login(_failed_login(ValueError({"C": "28000"})), "28000")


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
