"""Bounded placement and persisted-wave invariants."""

from __future__ import annotations

from copy import deepcopy
from itertools import permutations

import pytest

from tools._studio_placement import advance, initial

HOST = {"tenant": "red", "skill": "square", "slots": 2}
POLICY: dict = {
    "hosts": {"west": dict(HOST, slots=1), "east": HOST},
    "quotas": {"red": 2},
    "attempts": 2,
}
JOB = {"id": "j1", "tenant": "red", "skill": "square", "value": 4}


@pytest.mark.parametrize(
    "patch",
    [
        {"extra": 1},
        {"attempts": True},
        {"attempts": 4},
        {"attempts": 0},
        {"hosts": {}},
        {"hosts": {"East": HOST}},
        {"hosts": {"east": dict(HOST, slots=False)}},
        {"hosts": {"east": dict(HOST, slots=9)}},
        {"hosts": {"east": dict(HOST, tenant="other")}},
        {"hosts": {"east": dict(HOST, skill="exec")}},
        {"hosts": {"east": dict(HOST, extra=1)}},
        {"hosts": {f"h{i}": HOST for i in range(17)}},
        {"quotas": {"red": 0}},
        {"quotas": {"red": 33}},
        {"quotas": {"red": 2.0}},
        {"quotas": {"red": 2, **{f"t{i}": 1 for i in range(16)}}},
    ],
)
def test_invalid_policy(patch: dict) -> None:
    with pytest.raises(ValueError):
        initial(dict(POLICY, **patch), [])


@pytest.mark.parametrize(
    "patch",
    [
        {"id": "a" * 25},
        {"id": "a\n"},
        {"id": []},
        {"tenant": []},
        {"tenant": "blue"},
        {"skill": "unknown"},
        {"value": True},
        {"value": -1},
        {"value": 1000},
        {"attempt": 1},
    ],
)
def test_invalid_job(patch: dict) -> None:
    with pytest.raises(ValueError):
        initial(POLICY, [dict(JOB, **patch)])


def test_job_bounds_and_ownership() -> None:
    jobs = [dict(JOB, id=f"j{i}", value=999) for i in range(256)]
    policy = deepcopy(POLICY)
    state = initial(policy, jobs)
    assert len(state["jobs"]) == 256
    policy["hosts"]["east"]["slots"] = 1
    jobs[0]["value"] = 0
    assert state["policy"] == POLICY and state["jobs"][0]["value"] == 999
    for invalid in [[JOB, JOB], jobs + [dict(JOB, id="other")]]:
        with pytest.raises(ValueError):
            initial(policy, invalid)
    empty = initial(POLICY, [])
    assert advance(empty, [], {}) == empty


def test_placement_ceilings_isolation_and_drain() -> None:
    hosts = dict(
        POLICY["hosts"],
        north=dict(HOST, tenant="blue"),
        south=dict(HOST, skill="double"),
    )
    policy = dict(POLICY, hosts=hosts, quotas={"red": 3, "blue": 1})
    jobs = [dict(JOB, id=f"j{i}") for i in range(4)]
    jobs.extend(
        [
            dict(JOB, id="d", skill="double"),
            dict(JOB, id="b", tenant="blue"),
            dict(JOB, id="c", tenant="blue"),
        ]
    )
    start = initial(policy, jobs)
    for order in permutations(hosts):
        wave = advance(start, list(order), {})
        assert [j["host"] for j in wave["jobs"]] == [
            "east",
            "west",
            "east",
            None,
            None,
            "north",
            None,
        ]
        drained = advance(
            wave, ["south"], {"j0": True, "j1": True, "j2": True, "b": True}
        )
        assert [j["host"] for j in drained["jobs"]] == [None] * 4 + [
            "south",
            None,
            None,
        ]
    assert start == initial(policy, jobs)


def test_lost_and_failed_wave_quarantines_and_exhausts() -> None:
    start = initial(POLICY, [JOB, dict(JOB, id="j2")])
    wave = advance(start, ["east"], {})
    retry = advance(wave, ["east", "west"], {"j2": True})
    assert retry["quarantine"] == ["east"]
    assert retry["jobs"] == [
        dict(JOB, status="running", attempt=2, host="west"),
        dict(JOB, id="j2", status="done", attempt=1, host=None),
    ]
    final = advance(retry, [], {"j1": False})
    assert final["quarantine"] == ["east", "west"]
    assert final["jobs"][0] == dict(JOB, status="failed", attempt=2, host=None)
    assert advance(final, ["east", "west"], {}) == final
    with pytest.raises(ValueError):
        advance(final, [], {"j1": True})


def test_no_retry_and_rejected_calls_are_atomic() -> None:
    wave = advance(initial(dict(POLICY, attempts=1), [JOB]), ["east"], {})
    saved = deepcopy(wave)
    invalid: list[tuple[list[str], dict]] = [
        (["east", "east"], {}),
        (["unknown"], {}),
        ([], {"j1": 1}),
        ([], {"other": True}),
        ([], {"j1": True, "other": False}),
    ]
    for healthy, results in invalid:
        with pytest.raises(ValueError):
            advance(wave, healthy, results)
        assert wave == saved
    assert advance(wave, ["west"], {})["jobs"][0]["status"] == "failed"


@pytest.mark.parametrize(
    "patch",
    [
        {"attempt": False},
        {"attempt": 0},
        {"attempt": 2},
        {"status": "queued"},
        {"status": "invented"},
        {"status": "done"},
        {"host": None},
        {"host": "absent"},
        {"skill": "double"},
        {"unexpected": 0},
        {"host": []},
    ],
)
def test_reject_bad_running_record(patch: dict) -> None:
    wave = advance(initial(POLICY, [JOB]), ["east"], {})
    wave["jobs"][0].update(patch)
    with pytest.raises(ValueError):
        advance(wave, [], {})


def test_reject_corrupt_snapshot() -> None:
    wave = advance(initial(POLICY, [JOB, dict(JOB, id="j2")]), ["east"], {})
    invalid: list[dict] = [
        {"extra": 1},
        {"quarantine": ["east"]},
        {"quarantine": ["west"]},
        {"quarantine": ["unknown"]},
        {"quarantine": ["west", "west"]},
        {"policy": dict(POLICY, quotas={"red": 1})},
        {"policy": dict(POLICY, hosts={"east": dict(HOST, slots=1)})},
    ]
    for patch in invalid:
        with pytest.raises(ValueError):
            advance(dict(wave, **patch), [], {})


def test_multi_slot_loss_drains_until_another_host_is_admitted() -> None:
    state = initial(POLICY, [JOB, dict(JOB, id="j2")])
    first = advance(state, ["east"], {})
    waiting = advance(first, ["east"], {})
    assert waiting["quarantine"] == ["east"]
    assert all(
        job["status"] == "queued" and job["attempt"] == 1 for job in waiting["jobs"]
    )
    retry = advance(waiting, ["west"], {})
    next_wave = advance(retry, ["west"], {"j1": True})
    assert [job["status"] for job in next_wave["jobs"]] == ["done", "running"]
    done = advance(next_wave, ["west"], {"j2": True})
    assert all(job["status"] == "done" and job["attempt"] == 2 for job in done["jobs"])
    assert advance(done, ["east", "west"], {}) == done
