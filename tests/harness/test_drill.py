"""Safety boundaries and end-to-end checks for the synthetic recovery lab."""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from maple.durable import DurableError
from maple.harness import drill


def test_missing_tools_fail_before_creating_lab(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("PATH", "")
    with pytest.raises(DurableError, match="DRILL_POSTGRES_REQUIRED"):
        drill._postgres_bin()


@pytest.mark.skipif(os.name != "posix", reason="Unix permissions")
def test_writable_postgres_binary_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for name in ("initdb", "postgres", "pg_ctl"):
        path = tmp_path / name
        path.touch()
        path.chmod(0o777 if name == "postgres" else 0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(DurableError, match="DRILL_UNTRUSTED_POSTGRES"):
        drill._postgres_bin()


def test_opaque_provider_does_not_hide_duplicate_calls(tmp_path: Path) -> None:
    ledger = tmp_path / "opaque.sqlite"
    drill._post(ledger, "same", True)
    drill._post(ledger, "same", True)
    with pytest.raises(DurableError, match="DRILL_PROVIDER_MISMATCH"):
        drill._check_ledger(ledger, "same", True, 2)


@pytest.mark.durable
@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="set MAPLE_TEST_HARNESS_DRILL=1 with private PostgreSQL 17 tools",
)
def test_drill_isolated_crash_recovery(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAPLE_PG_PORT", "invalid")
    monkeypatch.setenv("PGHOST", "invalid")
    monkeypatch.setenv("PGPORT", "invalid")
    monkeypatch.setenv("PGDATA", "/invalid")
    report = drill.run_drill()
    assert json.loads(json.dumps(report)) == report
    assert report["passed"] is True
    lab = Path(report["lab"])
    assert lab.stat().st_mode & 0o077 == 0
    assert not (lab / "data" / "postmaster.pid").exists()
    assert report["keyed"]["run_id"] != report["opaque"]["run_id"]
    for policy, state, calls in (
        ("keyed", "succeeded", 2),
        ("opaque", "needs_reconciliation", 1),
    ):
        outcome = report[policy]
        assert outcome["state"] == state
        assert outcome["calls"] == calls
        assert outcome["updates"] == 1
        assert outcome["approved"] and outcome["receipt_replayed"]


def test_keyed_updates_reuse_only_the_same_effect(tmp_path: Path) -> None:
    ledger = tmp_path / "keyed.sqlite"
    assert drill._post(ledger, "first", False) == 1
    assert drill._post(ledger, "other", False) == 2
    assert drill._post(ledger, "first", False) == 1


@pytest.mark.skipif(os.name != "posix", reason="SIGKILL requires Unix")
def test_crash_must_be_confirmed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess([], 0),
    )
    with pytest.raises(DurableError, match="DRILL_CRASH_FAILED"):
        drill._crash(tmp_path, "keyed")


def test_missing_commit_is_not_accepted_as_crash_evidence(tmp_path: Path) -> None:
    with pytest.raises(DurableError, match="DRILL_PROVIDER_UNAVAILABLE"):
        drill._check_ledger(tmp_path / "empty.sqlite", "same", False, 1)


@pytest.mark.skipif(os.name != "posix", reason="Unix permissions")
def test_lab_rejects_shared_unprotected_temp(monkeypatch: pytest.MonkeyPatch) -> None:
    import tempfile

    with tempfile.TemporaryDirectory(dir="/tmp") as directory:
        path = Path(directory)
        path.chmod(0o777)
        monkeypatch.setattr(tempfile, "gettempdir", lambda: directory)
        with pytest.raises(DurableError, match="DRILL_UNTRUSTED_TEMP"):
            drill._private_lab()
        assert not list(path.iterdir())


@pytest.mark.skipif(os.name != "posix", reason="Unix sockets")
def test_lab_refuses_long_socket_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    long_path = tmp_path / ("d" * 60)
    long_path.mkdir()
    monkeypatch.setattr(drill.tempfile, "gettempdir", lambda: str(long_path))
    with pytest.raises(DurableError, match="DRILL_TEMP_PATH_TOO_LONG"):
        drill._private_lab()
    assert not list(long_path.iterdir())
