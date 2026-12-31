"""Exercise the journal with independent connections and disposable local data."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from types import SimpleNamespace
from typing import Any, Callable
from uuid import UUID

import pytest

from maple.agent_harness import _journal
from maple.agent_harness._journal import Journal

REQUEST = ("org", "user", "key", "goal", ["one"], 10, 6)
FRAME = dict(text="ok", route="local", tokens=4, attempts=1, dropped=0)


@pytest.mark.parametrize("platform", ["nt", "other"])
def test_non_posix_refused_before_creation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, platform: str
) -> None:
    if os.name != platform:
        monkeypatch.setattr(_journal, "os", SimpleNamespace(name=platform))
    with pytest.raises(ValueError, match="POSIX"):
        Journal(tmp_path / "runs.db")
    assert list(tmp_path.iterdir()) == []


@pytest.fixture
def journal(tmp_path: Path) -> Journal:
    if os.name != "posix":
        pytest.skip("Journal requires POSIX file permissions")
    tmp_path.chmod(0o700)
    return Journal(tmp_path / "runs.db")


@pytest.mark.skipif(os.name != "posix", reason="POSIX file permissions")
def test_private_files(tmp_path: Path) -> None:
    path = tmp_path / "db"
    tmp_path.chmod(0o755)
    with pytest.raises(PermissionError):
        Journal(path)
    assert not path.exists()
    tmp_path.chmod(0o700)
    journal = Journal(path)
    assert path.stat().st_mode & 0o777 == 0o600
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(PermissionError):
        Journal(link)
    with pytest.raises(PermissionError):
        Journal(tmp_path)
    path.chmod(0o640)
    with pytest.raises(PermissionError):
        journal.history("org")
    with pytest.raises(PermissionError):
        Journal(path)
    path.chmod(0o600)
    os.link(path, tmp_path / "alias")
    with pytest.raises(PermissionError):
        Journal(path)


@pytest.mark.parametrize(
    "index,value",
    [
        (0, ""),
        (1, "é"),
        (2, "x" * 65),
        (2, "key\n"),
        (2, None),
        (3, " "),
        (3, "é" * 513),
        (3, "\ud800"),
        (4, ()),
        (4, []),
        (4, ["x"] * 9),
        (4, ["x.y"]),
        (5, 0),
        (5, True),
        (5, 1_000_001),
        (6, -1),
        (6, 1.0),
        (6, 1_000_001),
        (7, "bad"),
    ],
)
def test_invalid_submit(journal: Journal, index: int, value: object) -> None:
    request: list[Any] = [*REQUEST, None]
    request[index] = value
    with pytest.raises(ValueError):
        journal.submit(*request)
    assert journal.history("org") == []


def test_boundaries(journal: Journal) -> None:
    run = journal.submit(
        "a" * 64, "A_1", "-", "é" * 512, ["s"] * 8, 1_000_000, 1_000_000
    )
    assert UUID(run["id"]).hex == run["id"]
    journal.claim("a" * 64, run["id"], 0)
    frame = dict(FRAME, text="é" * 2048, tokens=1_000_000)
    saved = journal.finish("a" * 64, run["id"], 1, frame)
    assert saved["frames"] == [frame]
    assert saved["spent"] == 1_000_000


@pytest.mark.parametrize(
    "frame",
    [
        {},
        dict(FRAME, other=0),
        dict(FRAME, tokens=True),
        dict(FRAME, tokens=7),
        dict(FRAME, tokens=-1),
        dict(FRAME, attempts=0),
        dict(FRAME, dropped=-1),
        dict(FRAME, dropped=1),
        dict(FRAME, attempts=9),
        dict(FRAME, attempts=1.0),
        dict(FRAME, dropped=False),
        dict(FRAME, text="é" * 2049),
        dict(FRAME, text=None),
        dict(FRAME, route="a/b"),
    ],
)
def test_invalid_result_preserves_reservation(
    journal: Journal, frame: dict[str, Any]
) -> None:
    uid = journal.submit(*REQUEST)["id"]
    claimed = journal.claim("org", uid, 0)
    with pytest.raises(ValueError):
        journal.finish("org", uid, 1, frame)
    assert journal.get("org", uid) == claimed


def test_restart_and_replay(journal: Journal, tmp_path: Path) -> None:
    request = (*REQUEST[:4], ["one", "two"], 10, 6)
    created = journal.submit(*request)
    uid = created["id"]
    assert created == dict(
        id=uid,
        actor="user",
        goal="goal",
        team=["one", "two"],
        budget=10,
        reserve=6,
        spent=0,
        parent=None,
        status="queued",
        revision=0,
        reviewer=None,
        frames=[],
    )
    assert journal.claim("org", uid, 0) == dict(
        created, revision=1, status="running", spent=6
    )
    first = journal.finish("org", uid, 1, FRAME)
    assert first == dict(created, revision=2, status="queued", spent=4, frames=[FRAME])
    restarted = Journal(tmp_path / "runs.db")
    assert restarted.submit(*request) == first
    assert restarted.claim("org", uid, 2)["spent"] == 10
    second = dict(FRAME, text="final", tokens=3)
    review = restarted.finish("org", uid, 3, second)
    assert review == dict(
        created, revision=4, status="review", spent=7, frames=[FRAME, second]
    )
    with pytest.raises(PermissionError):
        journal.decide("org", "user", uid, 4, True)
    with pytest.raises(ValueError):
        invalid: Any = 1
        journal.decide("org", "other", uid, 4, invalid)
    with pytest.raises(RuntimeError):
        journal.decide("org", "other", uid, 3, True)
    with pytest.raises(RuntimeError):
        journal.submit("org", "user", "new", *request[3:], parent=uid)
    completed = journal.decide("org", "other", uid, 4, True)
    assert completed == dict(review, revision=5, status="completed", reviewer="other")
    with pytest.raises(PermissionError):
        journal.submit("org", "other", *REQUEST[2:], parent=uid)
    branch = journal.submit("org", "user", "new", *request[3:], parent=uid)
    assert branch == dict(created, id=branch["id"], parent=uid)
    assert journal.get("org", uid) == completed


def test_unknown_outcome_and_exhaustion(journal: Journal, tmp_path: Path) -> None:
    uid = journal.submit(*REQUEST)["id"]
    running = journal.claim("org", uid, 0)
    reopened = Journal(tmp_path / "runs.db")
    for revision in (0, 1):
        with pytest.raises(RuntimeError):
            reopened.claim("org", uid, revision)
    with pytest.raises(RuntimeError):
        reopened.finish("org", uid, 0, FRAME)
    with pytest.raises(RuntimeError):
        reopened.fail("org", uid, 0)
    held = reopened.fail("org", uid, 1)
    assert held == dict(running, status="held", revision=2)
    with pytest.raises(RuntimeError):
        journal.claim("org", uid, 2)
    with pytest.raises(RuntimeError):
        journal.finish("org", uid, 2, FRAME)
    short = journal.submit("org", "user", "short", "goal", ["one", "two"], 9, 6)
    journal.claim("org", short["id"], 0)
    saved = journal.finish("org", short["id"], 1, FRAME)
    assert journal.claim("org", short["id"], 2) == dict(
        saved, status="failed", revision=3
    )


def test_isolation_and_key_conflicts(journal: Journal) -> None:
    saved = journal.submit(*REQUEST)
    uid = saved["id"]
    for index, change in [(3, "other"), (4, ["two"]), (5, 11), (6, 5)]:
        request: list[Any] = list(REQUEST)
        request[index] = change
        with pytest.raises(RuntimeError):
            journal.submit(*request)
    with pytest.raises(ValueError):
        journal.claim("org", uid, False)
    with pytest.raises(LookupError):
        journal.get("else", uid)
    with pytest.raises(LookupError):
        journal.claim("else", uid, 0)
    with pytest.raises(LookupError):
        journal.submit("else", *REQUEST[1:], parent=uid)
    assert journal.history("org") == [saved]
    other = journal.submit("else", *REQUEST[1:])
    assert journal.history("else") == [other]
    peer = journal.submit("org", "peer", *REQUEST[2:])
    assert len({uid, other["id"], peer["id"]}) == 3


def test_latest_fifty(journal: Journal) -> None:
    runs = [journal.submit("org", "user", str(i), *REQUEST[3:]) for i in range(51)]
    assert journal.history("org") == runs[::-1][:50]


def race(action: Callable[[int], dict[str, Any]]) -> list[dict[str, Any]]:
    barrier = Barrier(2)

    def run(index: int) -> dict[str, Any] | None:
        barrier.wait(timeout=5)
        try:
            return action(index)
        except RuntimeError:
            return None

    with ThreadPoolExecutor(2) as pool:
        return [row for row in pool.map(run, range(2)) if row is not None]


def test_concurrent_transitions(journal: Journal) -> None:
    first, duplicate = race(lambda _: journal.submit(*REQUEST))
    assert first == duplicate
    uid = first["id"]
    assert race(lambda _: journal.claim("org", uid, 0)) == [
        dict(first, revision=1, status="running", spent=6)
    ]
    (review,) = race(lambda _: journal.finish("org", uid, 1, FRAME))
    assert review["frames"] == [FRAME]
    (decision,) = race(lambda i: journal.decide("org", f"peer{i}", uid, 2, bool(i)))
    assert (
        decision["status"]
        == {"peer0": "denied", "peer1": "completed"}[decision["reviewer"]]
    )
    assert journal.history("org") == [decision]


def test_denied_run_is_terminal(journal: Journal) -> None:
    uid = journal.submit(*REQUEST)["id"]
    journal.claim("org", uid, 0)
    journal.finish("org", uid, 1, FRAME)
    with pytest.raises(LookupError):
        journal.decide("else", "peer", uid, 2, True)
    denied = journal.decide("org", "peer", uid, 2, False)
    assert denied["status"] == "denied"
    with pytest.raises(RuntimeError):
        journal.decide("org", "peer", uid, 3, True)
    with pytest.raises(RuntimeError):
        journal.submit("org", "user", "branch", *REQUEST[3:], parent=uid)
    assert journal.submit(*REQUEST) == denied
