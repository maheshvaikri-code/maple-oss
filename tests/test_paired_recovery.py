"""Paired recovery contract without Temporal, PostgreSQL or child workers."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from benchmarks import paired_recovery as paired


def _report(engine: str, setup: float = 1.0, recovery: float = 2.0) -> str:
    return json.dumps(
        dict(
            engine=engine,
            setup_s=setup,
            recovery_s=recovery,
            result=1,
            calls=2,
            updates=1,
        )
    )


@pytest.mark.parametrize(
    "change",
    [
        {"engine": "temporal"},
        {"setup_s": 0.0},
        {"setup_s": "1.0"},
        {"setup_s": float("nan")},
        {"recovery_s": float("inf")},
        {"recovery_s": -1.0},
        {"recovery_s": True},
        {"result": True},
        {"result": 2},
        {"calls": 1},
        {"calls": 2.0},
        {"updates": 2},
        {"updates": True},
        {"extra": 1},
    ],
)
def test_invalid_sample(change: dict[str, object]) -> None:
    report = json.loads(_report("maple"))
    report.update(change)
    with pytest.raises(ValueError):
        paired._parse(json.dumps(report), "maple")


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "[]",
        "{}",
        _report("maple") * 2,
        '{"calls":1,' + _report("maple")[1:],
    ],
)
def test_missing_or_ambiguous_sample(raw: str) -> None:
    with pytest.raises(ValueError):
        paired._parse(raw, "maple")


@pytest.mark.parametrize("failure", [None, "timeout", "wrong engine"])
def test_run_pairs(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capfd: pytest.CaptureFixture[str],
    failure: str | None,
) -> None:
    calls: list[tuple[str, Path]] = []

    def maple(root: Path) -> None:
        calls.append(("maple", root))
        if len(calls) == 8 and failure:
            if failure == "timeout":
                raise TimeoutError("private detail")
            print(_report("temporal"))
            return
        print(_report("maple", float(len(calls)), 0.5))

    async def temporal(root: Path) -> None:
        os.write(1, b"private banner\n")
        calls.append(("temporal", root))
        print(_report("temporal", 0.25, float(len(calls))))

    monkeypatch.setitem(
        sys.modules,
        "benchmarks.durable_temporal",
        SimpleNamespace(_maple=maple, _temporal=temporal),
    )
    monkeypatch.setattr(sys, "argv", ["paired_recovery"])
    make_dir = paired.tempfile.mkdtemp
    monkeypatch.setattr(
        paired.tempfile,
        "mkdtemp",
        lambda prefix, dir: make_dir(prefix=prefix, dir=tmp_path),
    )
    status = paired.main()
    out, err = capfd.readouterr()
    os.write(1, b"restored")
    assert capfd.readouterr().out == "restored"
    assert "private banner" not in out + err
    orders = [["maple", "temporal"], ["temporal", "maple"]] * 2
    assert [engine for engine, _ in calls] == [e for pair in orders for e in pair]
    assert len({root for _, root in calls}) == 4
    assert all(calls[i][1] == calls[i + 1][1] for i in range(0, 8, 2))
    for _, root in calls:
        assert root.is_dir() and str(root) in err
        if sys.platform != "win32":
            assert not root.stat().st_mode & 0o077
    assert "private detail" not in err
    if failure:
        assert status != 0 and out == ""
        return
    assert status == 0 and str(tmp_path) not in out
    report = json.loads(out)
    assert report["release_ready"] is False
    assert [trial["order"] for trial in report["trials"]] == orders
    assert report["trials"][1]["temporal"] == {"setup_s": 0.25, "recovery_s": 3.0}
    assert report["medians"] == {
        "maple": {"setup_s": 4.5, "recovery_s": 0.5},
        "temporal": {"setup_s": 0.25, "recovery_s": 4.5},
    }


def test_reject_arguments(
    monkeypatch: pytest.MonkeyPatch, capfd: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(sys, "argv", ["paired_recovery", "unexpected"])
    assert paired.main() != 0
    assert capfd.readouterr().out == ""
