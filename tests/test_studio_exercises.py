"""Exercise the private Studio operations boundary without production effects."""

from __future__ import annotations

import json
import os
import shutil
import socket
import sys
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from maple.timetravel import TimeTravel
from tests.studio_exercise_lab import exercise_logic
from tests.time_travel_lab import cluster
from tools._studio_exercises import Exercises, _team


def _assert_storage_refused(root: Path) -> None:
    before = {p.name: p.read_bytes() for p in root.iterdir()}
    with patch("tools._studio_exercises.step") as step, patch(
        "tools._studio_exercises.TemporaryDirectory"
    ) as temporary:
        with pytest.raises(ValueError, match="Expected a private exercise directory"):
            Exercises(root)
        step.assert_not_called()
        temporary.assert_not_called()
    assert {p.name: p.read_bytes() for p in root.iterdir()} == before


def test_rejection_before_effects(tmp_path: Path) -> None:
    lab = exercise_logic(tmp_path)
    before = lab.snapshot()
    invalid: list[tuple[str, dict[str, Any]]] = [
        ("team", {}),
        ("team", {"goal": ["Review access"]}),
        ("team", {"goal": "Review access", "approve": True}),
        ("team", {"goal": "Review secrets"}),
        ("branch", {}),
        ("branch", {"budget": 800, "id": "other"}),
        ("compare", {}),
        ("restore", {}),
        ("unknown", {}),
        *[
            ("branch", {"budget": n})
            for n in (None, ["100"], 99, 10001, "100", 100.0, True, 1200)
        ],
        *[
            (name, {"path": "/tmp"})
            for name in (
                "backup",
                "restore",
                "readiness",
                "replay",
                "compare",
                "connectors",
            )
        ],
    ]
    for op, fields in invalid:
        with pytest.raises(ValueError):
            lab.apply(op, fields)
        assert lab.snapshot() == before
        assert not list(tmp_path.iterdir())


def _travel(lab: Exercises) -> None:
    assert lab.snapshot()["checkpoints"] == ["request", "offers", "selection", "draft"]
    original = lab.apply("replay", {})
    assert original["state"]["budget"] == 1200
    original["state"].clear()
    assert lab.apply("branch", {"budget": 100})["selected"] is None
    change = lab.apply("compare", {})
    assert change["reusedStages"] == 2
    assert change["baseline"]["supplier"] == "Alder"
    assert change["candidate"]["eligible"] is False
    assert change["candidate"]["newTokens"] == 80
    lab.snapshot()["receipts"].clear()
    assert "compare" in lab.snapshot()["receipts"]
    assert lab.apply("branch", {"budget": 10000})["selected"] == "Alder"
    assert "compare" not in lab.snapshot()["receipts"]
    assert lab.apply("replay", {})["state"]["budget"] == 1200


def test_offline_branch_capacity(tmp_path: Path) -> None:
    lab = exercise_logic(tmp_path)
    _travel(lab)
    for number in range(30):
        lab.apply("branch", {"budget": 101 + number})
    before = lab.snapshot()
    with pytest.raises(ValueError, match="capacity"):
        lab.apply("branch", {"budget": 500})
    assert lab.snapshot() == before


@pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)
def test_dedicated_native_journal(tmp_path: Path) -> None:
    with cluster() as db:
        lab = Exercises(tmp_path, db=db)
        _travel(lab)
        assert [r["settings"]["budget"] for r in TimeTravel(db, "red").history()] == [
            1200,
            100,
            10000,
        ]
        assert not TimeTravel(db, "blue").history()
        assert lab.apply("readiness", {})["journal"] == "PostgreSQL"


@pytest.mark.parametrize("goal", ["Review access", "Review billing", "Review delivery"])
def test_team_cannot_release(tmp_path: Path, goal: str) -> None:
    if os.name != "posix":
        _assert_storage_refused(tmp_path)
        with pytest.raises(ValueError, match="expected a local POSIX path"):
            _team(tmp_path, goal)
        assert not list(tmp_path.iterdir())
        return
    result = Exercises(tmp_path).apply("team", {"goal": goal})
    assert result["steps"] == ["research", "review"]
    assert result["spent"] == 72
    assert result["status"] == "review" and not result["approved"]
    assert result["output"] == "Output withheld until approval."
    assert not list(tmp_path.iterdir())


def test_no_remote_probe_or_credentials(tmp_path: Path) -> None:
    lab = exercise_logic(tmp_path)
    with patch.object(socket, "create_connection", side_effect=AssertionError):
        result = lab.apply("connectors", {})
    assert result["mcp"] == "Sample in stock"
    assert result["channel"] == "slack.send"
    assert result["approvalRequired"] and result["delivery"] == "Not attempted"
    assert result["catalog"][1]["credential_required"]
    assert str(tmp_path) not in json.dumps(lab.snapshot())


def test_isolated_recovery_and_readiness(tmp_path: Path) -> None:
    if os.name != "posix":
        return _assert_storage_refused(tmp_path)
    lab = Exercises(tmp_path)
    assert not lab.apply("readiness", {})["restoreVerified"]
    lab.apply("branch", {"budget": 850})
    assert lab.apply("backup", {})["runs"] == 2
    current = lab.apply("branch", {"budget": 950})
    result = lab.apply("restore", {})
    assert result["verified"] and result["latest"]["budget"] == 850
    assert lab.snapshot()["branch"] == current
    readiness = lab.apply("readiness", {})
    assert readiness["privateStorage"] and readiness["restoreVerified"]
    assert readiness["deployment"].startswith("Blocked")
    lab.apply("backup", {})
    assert not lab.snapshot()["restored"]
    assert "readiness" not in lab.snapshot()["receipts"]


@pytest.mark.parametrize("damage", ["missing", "tampered", "symlink", "oversized"])
def test_corruption_never_replaces_live_data(tmp_path: Path, damage: str) -> None:
    if os.name != "posix":
        backup = tmp_path / "backup.json"
        if damage == "symlink":
            # Use a linked target without requiring Windows symlink privileges.
            target = tmp_path / "saved"
            target.write_bytes(b"untouched")
            os.link(target, backup)
        elif damage == "tampered":
            backup.write_bytes(b"tampered")
        elif damage == "oversized":
            backup.write_bytes(b"x" * 65537)
        return _assert_storage_refused(tmp_path)
    lab = Exercises(tmp_path)
    lab.apply("backup", {})
    lab.apply("restore", {})
    file = tmp_path / "backup.json"
    saved = file.rename(tmp_path / "saved")
    if damage == "symlink":
        file.symlink_to(saved)
    elif damage == "tampered":
        file.write_bytes(saved.read_bytes().replace(b"1200", b"1100"))
    elif damage == "oversized":
        file.write_bytes(b"x" * 65537)
    before = lab.snapshot()
    with pytest.raises(ValueError):
        lab.apply("restore", {})
    with pytest.raises(ValueError):
        lab.apply("readiness", {})
    assert lab.snapshot() == before
    assert lab.apply("replay", {})["state"]["budget"] == 1200


def test_shared_directory_rejected(tmp_path: Path) -> None:
    root = tmp_path / "shared"
    root.mkdir()
    root.chmod(0o755)
    _assert_storage_refused(root)


def test_windows_refuses_before_directory_creation(tmp_path: Path) -> None:
    with patch("tools._studio_exercises.os") as platform:
        platform.name = "nt"
        with pytest.raises(ValueError, match="Expected a private exercise directory"):
            Exercises(tmp_path / "exercises")
    assert not list(tmp_path.iterdir())
