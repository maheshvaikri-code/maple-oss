"""Local rollout and timer recovery boundaries."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from tools._enterprise_lifecycle import Rollout, exercise, route


def test_rollout_survives_restore_without_reopening_claims() -> None:
    rollout = Rollout()
    assert rollout.schedule("old", 4) == "v1"
    rollout.deploy(100)
    assert rollout.schedule("new", 5) == "v2"
    assert rollout.claim("old", 3) is None
    assert rollout.claim("old", 4) == "v1"
    rollout.deploy(0)
    snapshot = rollout.backup()
    assert rollout.restore(snapshot) == 2
    assert rollout.claim("old", 6) is None
    assert rollout.claim("new", 6) == "v2"
    with pytest.raises(ValueError, match="backup"):
        rollout.restore(snapshot)
    assert rollout.claim("new", 7) is None
    assert rollout.schedule("after", 0) == "v1"


def test_duplicate_submissions_and_competing_claims() -> None:
    rollout = Rollout()
    rollout.schedule("task", 2)
    with pytest.raises(ValueError, match="duplicate"):
        rollout.schedule("task", 0)
    assert rollout.claim("task", 1) is None
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: rollout.claim("task", 2), range(8)))
    assert results.count("v1") == 1
    assert results.count(None) == 7


def test_corrupt_or_foreign_backup_preserves_live_state() -> None:
    rollout = Rollout()
    rollout.schedule("job", 1)
    snapshot = rollout.backup()
    with pytest.raises(ValueError, match="backup"):
        Rollout().restore(snapshot)
    with pytest.raises(ValueError, match="backup"):
        rollout.restore(snapshot.replace(b"v1", b"v2"))
    assert rollout.claim("job", 1) == "v1"


def test_routing_and_input_bounds() -> None:
    assert route("job-0", 24) == "v1"
    assert route("job-0", 25) == "v2"
    rollout = Rollout()
    for invalid in [-1, 101, True]:
        with pytest.raises(ValueError):
            rollout.deploy(invalid)
    for name in ["", "a" * 65, "../bad"]:
        with pytest.raises(ValueError):
            rollout.schedule(name, 0)
    with pytest.raises(ValueError):
        rollout.schedule("job", -1)
    with pytest.raises(ValueError):
        rollout.claim("unknown", 0)
    for i in range(64):
        assert rollout.schedule(str(i), 0) == "v1"
    with pytest.raises(ValueError, match="capacity"):
        rollout.schedule("extra", 0)


def test_qualification_checks_both_canary_cohorts() -> None:
    assert exercise() == {"canary_runs": 2, "restored_runs": 10, "completed_runs": 11}
