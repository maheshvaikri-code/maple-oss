"""Release decisions must be bound to independent case and release declarations."""

from __future__ import annotations

import hashlib
import json
import os
import secrets
from pathlib import Path

import pytest

from maple.observe import Event, RateCard, sign, usage
from tools import observe_release_check as check


def _batch(
    key: bytes,
    release: str,
    *,
    score: int = 9500,
    cases: tuple[str, ...] = ("one", "two"),
) -> bytes:
    rows = []
    for case in cases:
        for kind in ("model", "eval"):
            raw = json.dumps(["tickets", release, case, kind], separators=(",", ":"))
            event = Event(
                "lab",
                "monitor",
                hashlib.sha256(raw.encode()).hexdigest(),
                release + case,
                1,
                kind,
                "ok",
                "worker",
                model="local",
                score_bp=score if kind == "eval" else None,
            )
            rows.append(
                usage(event, 2, 1, rates=RateCard("rates", 1, 3, 1, 3))
                if kind == "model"
                else event
            )
    return sign(rows, key)


@pytest.fixture
def evidence(tmp_path: Path) -> tuple[list[str], bytes, Path]:
    tmp_path.chmod(0o700)
    key = secrets.token_bytes(32)
    for filename, payload in [
        ("key", key),
        ("before", _batch(key, "before")),
        ("after", _batch(key, "after")),
    ]:
        path = tmp_path / filename
        path.write_bytes(payload)
        path.chmod(0o600)
    args = [
        "--tenant",
        "lab",
        "--producer",
        "monitor",
        "--dataset",
        "tickets",
        "--case",
        "one",
        "--case",
        "two",
        "--baseline",
        "before",
        "--candidate",
        "after",
        "--key-file",
        str(tmp_path / "key"),
        "--baseline-file",
        str(tmp_path / "before"),
        "--candidate-file",
        str(tmp_path / "after"),
        "--minimum-bp",
        "9000",
        "--maximum-drop-bp",
        "100",
        "--maximum-cost-nusd",
        "10",
    ]
    return args, key, tmp_path


def test_signed_decision(
    evidence: tuple[list[str], bytes, Path], capsys: pytest.CaptureFixture[str]
) -> None:
    args, key, root = evidence
    if os.name != "posix":
        assert check.main(args) == 1
        assert not capsys.readouterr().out
        return
    assert check.main(args) == 0
    out = capsys.readouterr()
    assert json.loads(out.out)["passed"] is True
    assert "monitor" not in out.out and "tickets" not in out.out
    assert not out.err
    assert check.main(args[:-1] + ["9"]) == 2
    assert json.loads(capsys.readouterr().out)["over_budget"] is True
    (root / "after").write_bytes(_batch(key, "after", score=9300))
    assert check.main(args) == 2
    assert json.loads(capsys.readouterr().out)["failed_cases"] == 2


@pytest.mark.parametrize(
    "fault",
    [
        "signature",
        "producer",
        "release",
        "missing",
        "extra",
        "duplicate",
        "unsafe",
        "scope",
        "args",
    ],
)
def test_refuse_invalid_evidence(
    fault: str,
    evidence: tuple[list[str], bytes, Path],
    capsys: pytest.CaptureFixture[str],
) -> None:
    args, key, root = evidence
    path = root / "after"
    if fault == "signature":
        path.write_bytes(_batch(secrets.token_bytes(32), "after"))
    elif fault == "producer":
        args[3] = "foreign"
    elif fault == "release":
        path.write_bytes(_batch(key, "elsewhere"))
    elif fault == "missing":
        for release in ("before", "after"):
            (root / release).write_bytes(_batch(key, release, cases=("one",)))
    elif fault == "extra":
        path.write_bytes(_batch(key, "after", cases=("one", "two", "three")))
    elif fault == "duplicate":
        args.extend(["--case", "one"])
    elif fault == "unsafe":
        path.chmod(0o644)
    elif fault == "scope":
        args[1] = "elsewhere"
    else:
        args.append("--sensitive-argument")
    assert check.main(args) == 1
    captured = capsys.readouterr()
    assert not captured.out
    assert captured.err == "Release evidence rejected.\n"
