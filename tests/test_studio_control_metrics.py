"""Studio control metrics on deterministic monitor snapshots."""

from __future__ import annotations

import pytest

from tools._studio_control_metrics import analytics, project

RULES = dict(queue=3, errors=2, capacity=80, slo_bp=6667, sla_bp=6666)
BIG = "999999999999999999999999"
MINUTE = 60000


def sample() -> dict:
    return dict(
        at=0,
        runtime=dict(queued=3, active=1, needs_reconciliation=0),
        nodes={},
        observe=dict(
            partial=False, errors=2, used=4, capacity=5, tokens=BIG, cost_nusd="0"
        ),
        sources=[
            dict(name=name, status="ok") for name in ("runtime", "policy", "observe")
        ],
    )


def point(at: int, healthy: bool = True) -> dict:
    return dict(project(sample(), RULES)[0], at=at, healthy=healthy)


@pytest.mark.parametrize(
    "change",
    [
        dict(queue=True),
        dict(errors=0),
        dict(capacity=101),
        dict(slo_bp=10001),
        dict(sla_bp=6668),
        dict(foo=1),
    ],
)
def test_invalid_rules(change: dict) -> None:
    with pytest.raises(ValueError):
        project(sample(), dict(RULES, **change))


@pytest.mark.parametrize(
    "change",
    [
        dict(errors=-1),
        dict(capacity=0),
        dict(tokens="1e4"),
        dict(cost_nusd=0),
        dict(partial=1),
    ],
)
def test_invalid_observe(change: dict) -> None:
    data = sample()
    data["observe"].update(change)
    with pytest.raises(ValueError):
        project(data, RULES)


def test_thresholds_and_precision() -> None:
    data = sample()
    snapshot, signals = project(data, RULES)
    assert snapshot == dict(
        at=0, healthy=True, queued=3, active=1, errors=2, tokens=BIG, cost_nusd="0"
    )
    assert signals == {
        "runtime.queue": "warning",
        "observe.errors": "warning",
        "observe.capacity": "warning",
    }
    data["runtime"].update(queued=2, active=0, needs_reconciliation=1)
    data["observe"].update(used=5, errors=1)
    assert project(data, RULES)[1] == {
        "runtime.no_workers": "critical",
        "runtime.reconciliation": "critical",
        "observe.capacity": "critical",
    }


def test_partial_observe_cannot_clear_errors_or_hide_capacity() -> None:
    data = sample()
    data["observe"].update(partial=True, errors=0)
    snapshot, signals = project(data, RULES)
    assert (
        snapshot["healthy"]
        and snapshot["errors"] is snapshot["tokens"] is snapshot["cost_nusd"] is None
    )
    assert signals["observe.errors"] == "unknown"
    assert signals["observe.capacity"] == "warning"
    data["observe"]["errors"] = 2
    assert project(data, RULES)[1]["observe.errors"] == "warning"


def test_invalid_source_states() -> None:
    data = sample()
    data["sources"][0]["status"] = "unavailable"
    with pytest.raises(ValueError):
        project(data, RULES)
    data["runtime"] = None
    data["sources"][0]["status"] = "disabled"
    with pytest.raises(ValueError):
        project(data, RULES)
    data["sources"].pop()
    with pytest.raises(ValueError):
        project(data, RULES)
    del data["sources"]
    with pytest.raises(ValueError):
        project(data, RULES)


def test_observe_alone_does_not_determine_health() -> None:
    data = sample()
    data["observe"] = None
    data["sources"][-1]["status"] = "unavailable"
    assert project(data, RULES)[0]["healthy"]
    data["nodes"] = None
    data["sources"][1]["status"] = "unavailable"
    assert not project(data, RULES)[0]["healthy"]


def test_missing_sources_and_disabled_observe() -> None:
    data = sample()
    data.update(runtime=None, nodes=None, observe=None)
    for source in data["sources"]:
        source["status"] = "unavailable"
    snapshot, signals = project(data, RULES)
    assert snapshot == dict(
        at=0,
        healthy=False,
        queued=None,
        active=None,
        errors=None,
        tokens=None,
        cost_nusd=None,
    )
    assert signals == {
        "runtime.unavailable": "critical",
        "policy.unavailable": "critical",
        "observe.unavailable": "warning",
        **dict.fromkeys(
            (
                "runtime.queue",
                "runtime.no_workers",
                "runtime.reconciliation",
                "observe.errors",
                "observe.capacity",
            ),
            "unknown",
        ),
    }
    data["sources"][-1]["status"] = "disabled"
    assert project(data, RULES)[1]["observe.unavailable"] == "unknown"


def test_empty_and_invalid_history() -> None:
    assert analytics([], RULES, 0) == dict(
        samples=0,
        missing=1440,
        availability_bp=None,
        budget_ms=None,
        slo="unknown",
        sla="unknown",
        history=[],
    )
    malformed: list[dict] = [
        dict(healthy=1),
        dict(at=False),
        dict(tokens="-2"),
        dict(active=-1),
        dict(extra="secret"),
    ]
    for bad in malformed:
        with pytest.raises(ValueError):
            analytics([dict(point(0), **bad)], RULES, 0)


def test_latest_per_minute_exact_budget_and_order() -> None:
    now = 1440 * MINUTE
    rows = [
        point(0),
        point(MINUTE),
        point(MINUTE + 1, False),
        point(2 * MINUTE),
        point(now),
        point(now + 1, False),
    ]
    result = analytics(rows, RULES, now)
    assert result == analytics(rows[::-1], RULES, now)
    assert result == dict(
        samples=3,
        missing=1437,
        availability_bp=6666,
        budget_ms=-6,
        slo="breached",
        sla="met",
        history=[rows[3], rows[4]],
    )


def test_full_window_crossing_25_utc_hours() -> None:
    rows = [point(i * MINUTE) for i in range(1, 1441)]
    result = analytics(rows, RULES, rows[-1]["at"])
    assert result["samples"] == 1440 and result["missing"] == 0
    assert result["budget_ms"] == 1440 * 6 * (10000 - RULES["slo_bp"])
    assert result["history"] == rows[118::60] + [rows[-1]]
