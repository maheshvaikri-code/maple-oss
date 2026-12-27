"""Disposable multi-site simulation on one trusted host."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from tools import studio_multisite_drill as drill

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1" or os.name != "posix",
        reason="opt in to disposable PostgreSQL 17",
    ),
]


def test_handoff_rebuild_and_handoff_again() -> None:
    steps = [
        "prepare",
        "verify_before",
        "fence",
        "verify_fenced",
        "promote",
        "verify_promoted",
        "reopen",
    ]
    assert drill.qualify() == {
        "handoffs": [steps, steps],
        "timelines": [1, 2, 3],
        "recovery": {"epoch": 2, "done": 12, "retried": 1},
        "rebuilt": {"epoch": 3, "done": 12, "generation": 2},
    }


def test_missing_fence_blocks_promotion(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(drill, "_fence", lambda *args: None)
    monkeypatch.setattr(
        drill, "_command", lambda *args: pytest.fail("unsafe promotion")
    )
    with pytest.raises(RuntimeError, match="verify_fenced"):
        drill.qualify()


def test_archive_replaced_after_departure(monkeypatch: pytest.MonkeyPatch) -> None:
    launch = drill._gateway

    def replace(
        archive: Path, pin: str, db: drill.Database, token: str, phase: str
    ) -> dict:
        prior = launch(archive, pin, db, token, phase)
        archive.chmod(0o600)
        archive.write_bytes(b"changed")
        return prior

    monkeypatch.setattr(drill, "_gateway", replace)
    monkeypatch.setattr(drill, "_fence", lambda *args: pytest.fail("unsafe fence"))
    with pytest.raises(RuntimeError, match="verify_before"):
        drill.qualify()
