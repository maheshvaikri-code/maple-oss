# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Exercise fixed Core/Web vectors and ensure drift blocks the entire report."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tools import workflow_parity as trial

_FAILURE = b"Workflow parity failed\n"


@pytest.mark.parametrize(
    "args", [[], ["--vectors"], ["private"], ["--vectors", "extra"]]
)
def test_offline_command(args: list[str]) -> None:
    result = subprocess.run(
        [sys.executable, "-O", "-m", "tools.workflow_parity", *args],
        cwd=Path(trial.__file__).resolve().parents[1],
        env={**os.environ, "PYTHONIOENCODING": "utf-16"},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    if args not in ([], ["--vectors"]):
        assert (result.returncode, result.stdout, result.stderr) == (1, b"", _FAILURE)
        return
    assert result.returncode == 0 and result.stderr == b""
    if not args:
        assert (
            result.stdout
            == b'{"cases":6,"failed_branch_blocked":true,"passed":true,"rejected":8}\n'
        )
        return
    vectors = json.loads(result.stdout)
    assert (
        result.stdout
        == (json.dumps(vectors, sort_keys=True, separators=(",", ":")) + "\n").encode()
    )
    assert [list(map(len, case["waves"])) for case in vectors] == [
        [1],
        [1, 1, 1],
        [1, 2, 1],
        [1, 2, 1, 2, 1],
        [1, 8, 1],
        [1] * 16,
    ]
    for case in vectors:
        assert case.keys() == {"waves", "web"}
        assert case["web"]["output"] == case["waves"][-1][0]


@pytest.mark.parametrize("fault", ["accept", "serialize", "wrong_order", "disclose"])
def test_drift_blocks_vector_emission(
    fault: str,
    monkeypatch: pytest.MonkeyPatch,
    capsysbinary: pytest.CaptureFixture[bytes],
) -> None:
    convert = trial.convert

    def altered(raw: bytes) -> dict[str, Any]:
        if fault == "accept":
            return {}
        pair = convert(raw)
        if "left" in pair["core"]["nodes"]:
            if fault == "serialize":
                return convert(trial._source([["start"], ["left"], ["right"], ["end"]]))
            if fault == "wrong_order":
                pair["core"]["nodes"]["start"]["fork"].reverse()
            if fault == "disclose":
                raise RuntimeError("private data")
        return pair

    monkeypatch.setattr(trial, "convert", altered)
    monkeypatch.setattr(sys, "argv", ["trial", "--vectors"])
    assert trial.main() == 1
    assert capsysbinary.readouterr() == (b"", _FAILURE)


def test_branch_failure_must_be_observed() -> None:
    # Dropping the failure would make a successful no-op run look sufficient.
    graph = trial.GraphDefinition(
        json.dumps(trial.convert(trial._source(trial._FORK))["core"])
    )
    with pytest.raises(RuntimeError, match="unexpected failure path"):
        trial._execute(graph, trial._FORK, fail="absent")
