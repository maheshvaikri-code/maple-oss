# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Guardrail projections against a private, tenant-bound Observe ledger."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, Dict

import pytest

from maple.autonomy.guardrails import Guardrails, StagePolicy
from maple.observe import Ledger, RateCard
from maple.observe.guardrails import GuardTrace


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    if os.name != "posix":
        pytest.skip("Ledger requires POSIX private storage")
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "ledger", "org")


def worker(ledger: Ledger, producer: str = "p1", trace: str = "t1") -> GuardTrace:
    return GuardTrace(ledger, producer=producer, trace_id=trace, agent="a-" + producer)


def transition(seq: int, action: str) -> Dict[str, Any]:
    return dict(
        seq=seq,
        event=action,
        generation=1,
        actor="private",
        evidence="private",
        recorded="2026-01-01T01:00:00.12345+01:00",
    )


@pytest.mark.parametrize(
    "bad",
    [
        {"seq": True},
        {"seq": 0},
        {"seq": 2**63},
        {"event": "private"},
        {"recorded": "private"},
        {"recorded": "2026-01-01T00:00:00"},
        {"recorded": "2026-01-01T00:00:00+99:00"},
        {"generation": False},
    ],
)
def test_invalid_batch_is_atomic(ledger: Ledger, bad: Dict[str, Any]) -> None:
    row = transition(2, "claim")
    row.update(bad)
    with pytest.raises(ValueError) as error:
        worker(ledger).durable({"events": [transition(1, "submit"), row]})
    assert "private" not in str(error.value)
    assert ledger.read() == []


@pytest.mark.parametrize(
    "decision",
    [
        ("private", "allow", "clear"),
        ("tool.after", "deny", "private"),
        ("model.before", "allow", "blocked"),
        ("run.start", "allow", "unbound"),
        ("run.start", "private", "review"),
    ],
)
def test_fixed_decisions_only(ledger: Ledger, decision: tuple[str, str, str]) -> None:
    with pytest.raises(ValueError):
        worker(ledger)(*decision)
    assert ledger.read() == []


def test_workers_replay_overlap_and_retention(ledger: Ledger) -> None:
    a, b = worker(ledger), worker(ledger, "p2")
    first, second = transition(123456789, "claim"), transition(123456790, "consume")
    status = dict(
        checkpoint={"prompt": "private"}, request_id="private", events=[first, second]
    )
    assert a.durable(status) == 2
    assert b.durable(status) == 0
    assert worker(ledger, trace="t2").durable(status) == 2
    assert a.summary()["transitions"] == {"claim": 1, "consume": 1}
    rows = ledger.read()
    assert rows[0].timestamp_ms == 1767225600123
    assert "private" not in repr(rows) and "123456789" not in repr(rows)
    with pytest.raises(ValueError, match="conflicting"):
        b.durable({"events": [dict(second, event="failed")]})
    ledger.prune(rows[0].timestamp_ms + 1, confirm=True)
    last = dict(
        transition(123456791, "completed"), recorded="2026-01-01T00:00:01+00:00"
    )
    assert b.durable({"events": [second, last]}) == 1
    assert a.summary()["transitions"] == {"completed": 1}


def test_cross_worker_summary_and_model_replays(ledger: Ledger) -> None:
    a, b = worker(ledger), worker(ledger, "p2")
    a("node.enter", "allow", "clear")
    b("node.exit", "deny", "blocked")
    b("tool.before", "require_approval", "review")
    params: Dict[str, Any] = dict(
        event_id="call",
        model="m",
        timestamp_ms=42,
        prompt_tokens=3,
        completion_tokens=2,
        cached_tokens=1,
        reasoning_tokens=1,
        rates=RateCard("v1", 5, 8, 1, 9),
    )
    assert a.model(**params) == 1
    assert a.model(**params) == 0
    assert b.model(**params) == 1
    assert worker(ledger, "p3", "t2").model(**params) == 1
    with pytest.raises(ValueError):
        params["completion_tokens"] = 3
        a.model(**params)
    result = b.summary()
    assert result["decisions"] == {"allow": 1, "deny": 1, "require_approval": 1}
    assert result["by_producer"].keys() == {"p1", "p2"}
    assert result["model_calls"] == 2
    assert result["cost_nusd"] == 56
    assert result == a.summary()


def test_reject_invalid_host_metadata(ledger: Ledger) -> None:
    for name in ("guard.durable", "", "private value"):
        with pytest.raises(ValueError):
            worker(ledger, name)
    with pytest.raises(ValueError):
        missing: Any = None
        worker(ledger).model(
            event_id="call",
            timestamp_ms=1,
            model="m",
            prompt_tokens=1,
            completion_tokens=1,
            rates=missing,
        )
    assert ledger.read() == []


def test_real_evaluation_omits_unbound_checks_and_rule_data(ledger: Ledger) -> None:
    trace = worker(ledger)
    policy = StagePolicy(
        '{"schema":1,"tenant":"org","revision":"private","stages":["tool.before"],'
        '"rules":[{"id":"private","stage":"tool.before","effect":"deny"}]}'
    )
    guards = Guardrails("org", policy, observe=trace)
    assert guards.check("tool.after", "private", {}).effect == "allow"
    assert (
        guards.check("tool.before", "private", {"private": "private"}).effect == "deny"
    )
    assert trace.summary()["decisions"] == {"deny": 1}
    assert len(ledger.read()) == 1
    assert "private" not in repr(ledger.read())


def test_status_window_limits(ledger: Ledger) -> None:
    trace = worker(ledger)
    assert trace.durable({"events": []}) == 0
    rows = [transition(i + 1, "claim") for i in range(257)]
    for events in [rows, rows[::-1][:2], [rows[0], rows[0]], None]:
        with pytest.raises(ValueError):
            trace.durable({"events": events})
    assert ledger.read() == []
    assert trace.durable({"events": rows[:256]}) == 256


def test_full_ledger_counts_isolated_failures_across_threads(
    tmp_path: Path, ledger: Ledger
) -> None:
    trace = worker(Ledger(tmp_path / "small", ledger.tenant, capacity=1))
    trace("run.start", "allow", "clear")
    assert trace.failures == 0
    policy = StagePolicy(
        '{"schema":1,"tenant":"org","revision":"r","stages":["tool.before"],'
        '"rules":[{"id":"r","stage":"tool.before","effect":"deny"}]}'
    )
    guards = Guardrails("org", policy, observe=trace)

    def check(_: int) -> str:
        return guards.check("tool.before", "t", {}).effect

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(check, range(12))) == ["deny"] * 12
    assert trace.failures == 12
    assert trace.summary()["decisions"] == {"allow": 1}
    with pytest.raises(ValueError, match="capacity"):
        trace("tool.after", "deny", "blocked")
    assert trace.failures == 13
