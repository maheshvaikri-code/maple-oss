"""Local witness for a supervised handoff, with no infrastructure required."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event
from typing import Callable

import pytest

from tools._studio_handoff import run

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX witness")
_ID = "ab01" * 8
_STEPS = [
    "prepare",
    "verify_before",
    "fence",
    "verify_fenced",
    "promote",
    "verify_promoted",
    "reopen",
]


def _exercise(
    root: Path, action: Callable[[str], bool], exercise: str = _ID, approved: str = _ID
) -> dict[str, list[str]]:
    return run(
        root,
        exercise,
        approved,
        prepare=lambda: action("prepare"),
        verify=lambda stage: action("verify_" + stage),
        fence=lambda: action("fence"),
        promote=lambda: action("promote"),
        reopen=lambda: action("reopen"),
    )


def _unexpected(step: str) -> bool:
    pytest.fail(f"unexpected callback {step}")


@pytest.mark.parametrize(
    "invalid", ["", _ID.upper(), _ID + "\n", _ID[:-1], "../" + _ID[3:], "０" * 32]
)
def test_malformed_approval(tmp_path: Path, invalid: str) -> None:
    with pytest.raises(ValueError):
        _exercise(tmp_path, _unexpected, invalid, invalid)
    with pytest.raises(ValueError):
        _exercise(tmp_path, _unexpected, _ID, "0" * 32)
    assert not list(tmp_path.iterdir())


def test_private_directory(tmp_path: Path) -> None:
    root = tmp_path / "root"
    root.mkdir(mode=0o700)
    link = tmp_path / "alias"
    link.symlink_to(tmp_path)
    for path in (link, link / "root", root / "..", root / "missing"):
        with pytest.raises(RuntimeError):
            _exercise(path, _unexpected)
    root.chmod(0o750)
    with pytest.raises(RuntimeError):
        _exercise(root, _unexpected)
    assert not list(root.iterdir())


def test_existing_link_never_followed(tmp_path: Path) -> None:
    target = tmp_path / "other"
    target.write_text("unchanged")
    (tmp_path / f"{_ID}.handoff").symlink_to(target)
    with pytest.raises(RuntimeError):
        _exercise(tmp_path, _unexpected)
    assert target.read_text() == "unchanged"


@pytest.mark.parametrize("stop", _STEPS)
@pytest.mark.parametrize("raises", [False, True])
def test_interruption_consumes_approval(
    tmp_path: Path, stop: str, raises: bool
) -> None:
    calls: list[str] = []

    def action(step: str) -> bool:
        calls.append(step)
        if step == stop and raises:
            raise OSError("sensitive details")
        return step != stop

    with pytest.raises(RuntimeError) as error:
        _exercise(tmp_path, action)
    assert "sensitive" not in str(error.value)
    assert calls == _STEPS[: _STEPS.index(stop) + 1]
    with pytest.raises(RuntimeError):
        _exercise(tmp_path, _unexpected)
    assert (tmp_path / f"{_ID}.handoff").read_text().splitlines() == [
        "claimed",
        *calls[:-1],
        "failed " + stop,
    ]


def test_truthy_non_boolean_denied(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError):
        run(
            tmp_path,
            _ID,
            _ID,
            prepare=lambda: 1,
            verify=_unexpected,
            fence=lambda: True,
            promote=lambda: True,
            reopen=lambda: True,
        )


def test_sync_required_before_preparation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail(fd: int) -> None:
        raise OSError("sensitive details")

    with monkeypatch.context() as patch:
        patch.setattr(os, "fsync", fail)
        with pytest.raises(RuntimeError):
            _exercise(tmp_path, _unexpected)
    with pytest.raises(RuntimeError):
        _exercise(tmp_path, _unexpected)


def test_serialized_and_single_use(tmp_path: Path) -> None:
    started, release = Event(), Event()
    evidence = tmp_path / f"{_ID}.handoff"

    def action(step: str) -> bool:
        assert evidence.read_text().splitlines() == [
            "claimed",
            *_STEPS[: _STEPS.index(step)],
        ]
        started.set()
        return release.wait(5)

    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(_exercise, tmp_path, action)
        try:
            assert started.wait(5)
            for other in (_ID, "0" * 32):
                with pytest.raises(RuntimeError):
                    _exercise(tmp_path, _unexpected, other, other)
        finally:
            release.set()
        assert future.result() == {"steps": _STEPS}
    with pytest.raises(RuntimeError):
        _exercise(tmp_path, _unexpected)
    assert evidence.read_text().splitlines() == ["claimed", *_STEPS]
    assert evidence.stat().st_mode & 0o777 == 0o600


def test_abrupt_exit_during_promotion(tmp_path: Path) -> None:
    import subprocess
    import sys

    script = """
import os
import sys
from pathlib import Path
from tools._studio_handoff import run

run(Path(sys.argv[1]), sys.argv[2], sys.argv[2],
    prepare=lambda: True, verify=lambda stage: True, fence=lambda: True,
    promote=lambda: os._exit(42), reopen=lambda: True)
"""
    child = subprocess.run(
        [sys.executable, "-c", script, str(tmp_path), _ID],
        cwd=Path(__file__).resolve().parents[1],
        timeout=10,
    )
    assert child.returncode == 42
    with pytest.raises(RuntimeError):
        _exercise(tmp_path, _unexpected)
    assert (tmp_path / f"{_ID}.handoff").read_text().splitlines() == [
        "claimed",
        *_STEPS[:4],
    ]
