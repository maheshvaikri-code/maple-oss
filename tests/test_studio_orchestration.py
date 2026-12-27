"""Admission, recovery and result fencing at the controller boundary."""

from __future__ import annotations

import json
from pathlib import Path
from threading import Barrier

import pytest

from tools import _studio_leases as leases
from tools._studio_leases import Ledger
from tools.studio_orchestration import main, supervise

HOST = dict(skill="double", tenant="a", slots=1)
POLICY = dict(hosts=dict(east=HOST, west=HOST), quotas=dict(a=2), attempts=2)
JOB = dict(id="one", skill="double", tenant="a", value=4)
HOSTS = ["east", "west"]


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "trial.db")


def test_reserved_before_parallel_launch(ledger: Ledger) -> None:
    barrier = Barrier(2)

    def run(host: str, skill: str, value: int) -> bool:
        rev, state = ledger.read()
        assert rev == 1 and state and {j["host"] for j in state["jobs"]} == set(HOSTS)
        barrier.wait(timeout=5)
        return True

    report = supervise(ledger, POLICY, [JOB, dict(JOB, id="two")], HOSTS, run)
    assert report["done"] == 2 and report["running"] == 0


def test_takeover_fences_late_result(
    ledger: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [leases.time_ns() // 10**9 + 1]
    monkeypatch.setattr(leases, "time_ns", lambda: now[0] * 10**9)

    def late(host: str, skill: str, value: int) -> bool:
        assert host == "east"
        now[0] += 61
        assert supervise(ledger, POLICY, [JOB], HOSTS)["done"] == 1
        return True

    with pytest.raises(RuntimeError):
        supervise(ledger, POLICY, [JOB], HOSTS, late)
    _, state = ledger.read()
    assert state and state["jobs"][0]["attempt"] == 2
    assert state["quarantine"] == ["east"]
    now[0] += 61
    assert (
        supervise(ledger, POLICY, [JOB], HOSTS, lambda *_: pytest.fail("replayed"))[
            "done"
        ]
        == 1
    )
    with pytest.raises(ValueError):
        supervise(ledger, POLICY, [dict(JOB, value=2)], HOSTS)


def test_worker_loss(ledger: Ledger) -> None:
    def down(*args: object) -> bool:
        raise TimeoutError

    report = supervise(ledger, POLICY, [JOB], HOSTS, down)
    assert report["failed"] == 1 and report["quarantined"] == 2


def test_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tmp_path.chmod(0o700)
    path = str(tmp_path / "trial.db")
    raw = json.dumps(dict(policy=POLICY, jobs=[JOB])).encode()
    for bad in (
        raw + b"x",
        b'{"jobs":[],"jobs":[]}',
        b"x" * 65537,
        raw.replace(b"4", b"true"),
    ):
        assert main([path], bad) == 2
        assert not Path(path).exists()
    assert main([path, "--drain", "secret"], raw) == 2
    assert "secret" not in capsys.readouterr().err
    assert main([path, "--drain", "east", "--drain", "west"], raw) == 1
    assert json.loads(capsys.readouterr().out)["queued"] == 1
    assert main([path, "--status"], b"") == 0
    assert json.loads(capsys.readouterr().out)["running"] == 0
    assert main([path], raw) == 2
    assert main([str(tmp_path / "new.db")], raw) == 0
    assert json.loads(capsys.readouterr().out)["done"] == 1


def test_pending_executor_fenced_after_takeover(
    ledger: Ledger, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = [leases.time_ns() // 10**9 + 1]
    monkeypatch.setattr(leases, "time_ns", lambda: now[0] * 10**9)
    hosts = {h: dict(HOST, slots=8) for h in ("east", "west", "south")}
    policy = dict(hosts=hosts, quotas=dict(a=17), attempts=1)
    jobs = [dict(JOB, id=f"j{i}", value=i) for i in range(17)]
    arrived = Barrier(16)
    finished = Barrier(16)
    calls = []

    def delayed(host: str, skill: str, value: int) -> bool:
        calls.append(value)
        if value == 16:
            return True
        if arrived.wait(timeout=10) == 0:
            now[0] += 61
            assert supervise(ledger, policy, jobs, list(hosts))["failed"] == 17
        finished.wait(timeout=10)
        return True

    with pytest.raises(RuntimeError):
        supervise(ledger, policy, jobs, list(hosts), delayed)
    assert sorted(calls) == list(range(16))
