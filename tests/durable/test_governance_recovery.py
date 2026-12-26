"""Verify the recovery command using only its own disposable cluster."""

import json
import os

import pytest

from tools import governance_recovery

pytestmark = pytest.mark.durable


@pytest.mark.skipif(
    os.getenv("MAPLE_TEST_HARNESS_DRILL") != "1",
    reason="requires disposable PostgreSQL 17 instances",
)
def test_governance_recovery(capsys: pytest.CaptureFixture[str]) -> None:
    governance_recovery.main()
    assert json.loads(capsys.readouterr().out) == {
        "version": 2,
        "grants": 1,
        "writer_loss_denied": True,
        "stale_ack_refused": True,
        "recovered": {"allowed": 1, "denied": 1},
        "resumed": {"allowed": 2, "denied": 2},
    }
