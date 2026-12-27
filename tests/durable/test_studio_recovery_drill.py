"""End-to-end recovery with disposable synchronous PostgreSQL and real workers."""

import os

import pytest

from tools.studio_recovery_drill import exercise

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1" or os.name != "posix",
        reason="opt in to isolated PostgreSQL 17 drills",
    ),
]


@pytest.mark.parametrize("failure", ["gateway", "writer", "combined"])
def test_recovery(failure: str) -> None:
    report = exercise(failure)
    assert report["mode"] == failure
    assert report["done"] == 12
    assert report["retried"] == int(failure != "writer")
    assert report["epoch"] == (1 if failure == "writer" else 2)
    assert report["events"] == 3
    assert report["promoted"] == (failure != "gateway")
