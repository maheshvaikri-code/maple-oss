"""Local-only coverage for the synthetic two-site recovery drill."""

from __future__ import annotations

import importlib.util
import os
import shutil
import sys

import pytest

from tests.graph_restart_site import _exchange, run

_posix_pipe = pytest.mark.skipif(
    os.name != "posix", reason="requires selectable POSIX pipes"
)


def test_site_count_checked_before_startup() -> None:
    with pytest.raises(ValueError):
        run([[sys.executable]])


def test_site_blocks_unknown_operand_before_spawn() -> None:
    with pytest.raises(ValueError, match="operand"):
        _exchange(["absent-interpreter"], 123, 21)


@_posix_pipe
@pytest.mark.parametrize(
    "source", ["print(22)", "print('9'*65536)", "print(21); raise SystemExit(1)"]
)
def test_site_rejects_bad_results(source: str) -> None:
    with pytest.raises(RuntimeError):
        _exchange([sys.executable, "-c", source], 20, 21)


@_posix_pipe
@pytest.mark.parametrize(
    "prefix", ["", "import os; print(21, flush=True); os.close(1); "]
)
def test_site_deadline(prefix: str) -> None:
    with pytest.raises(TimeoutError):
        _exchange(
            [sys.executable, "-c", prefix + "import time; time.sleep(10)"], 20, 21, 0.1
        )


@_posix_pipe
def test_site_restart_resumes_second_task_once() -> None:
    if (
        not shutil.which("pg_ctl")
        or not shutil.which("initdb")
        or importlib.util.find_spec("pg8000") is None
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("requires unprivileged local PostgreSQL tools")
    assert run([[sys.executable], [sys.executable]]) == {
        "state": "completed",
        "generation": 2,
        "calls": ["increment", "double"],
        "checkpoint": {"seed": 20, "subtotal": 21, "result": 42},
    }
