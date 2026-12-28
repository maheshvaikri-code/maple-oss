# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Offline quality controls and failure boundaries."""

from dataclasses import replace

import pytest

from tools import _enterprise_quality as quality


def test_scoped_search_rejects_foreign_only_hit() -> None:
    assert quality.retrieve("north", "beacon") is None
    assert quality.retrieve("south", "beacon") == ("south-b", "green")
    assert quality.retrieve("north", "signal") == ("north-a", "amber")
    assert quality.retrieve("south", "signal") == ("south-a", "blue")


@pytest.mark.parametrize(
    "tenant,query", [("unknown", "signal"), ("north", ""), ("north", "q" * 65)]
)
def test_invalid_search(tenant: str, query: str) -> None:
    with pytest.raises(ValueError):
        quality.retrieve(tenant, query)


def test_budget_refusal_precedes_dispatch(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected(prompt: str) -> str:
        pytest.fail("dispatched above budget")

    monkeypatch.setattr(quality, "_primary", unexpected)
    with pytest.raises(ValueError, match="budget"):
        quality.run("prompt-v1", budget=1)


def test_replay_drift_and_regression() -> None:
    baseline = quality.run("prompt-v1")
    candidate = quality.run("prompt-v2")
    first = candidate[0]
    for drift in [
        candidate[:-1],
        candidate[::-1],
        (replace(first, answer="blue"), *candidate[1:]),
    ]:
        with pytest.raises(ValueError, match="replay"):
            quality.gate(baseline, candidate, drift)
    broken = (
        replace(first, score=replace(first.score, trace_id="other")),
        *candidate[1:],
    )
    with pytest.raises(ValueError, match="trace"):
        quality.gate(baseline, broken, broken)


def test_consistent_wrong_answer_is_blocked(monkeypatch: pytest.MonkeyPatch) -> None:
    baseline = quality.run("prompt-v1")
    monkeypatch.setattr(quality, "_primary", lambda prompt: "blue")
    candidate = quality.run("prompt-v2")
    with pytest.raises(ValueError, match="regression"):
        quality.gate(baseline, candidate, candidate)


def test_version_drift_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(ValueError):
        quality.run("latest")
    monkeypatch.setitem(quality.PROMPTS, "prompt-v2", "edited")
    with pytest.raises(ValueError, match="fixture"):
        quality.exercise()


def test_exercise_reports_aggregates() -> None:
    report = quality.exercise()
    assert (
        report["baseline_passed"]
        == report["candidate_passed"]
        == report["replayed"]
        == 4
    )
    assert report["fallback_calls"] == 1
    assert report["simulated_nusd"] > 0
    assert "amber" not in str(report)


def test_budget_is_cumulative_and_bounded() -> None:
    assert len(quality.run("prompt-v2", budget=60)) == 4
    for amount in (59, 0, -1, True, quality.LIMIT_NUSD + 1):
        with pytest.raises(ValueError, match="budget"):
            quality.run("prompt-v2", budget=amount)


def test_oversized_output_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(quality, "_primary", lambda prompt: "a" * 17)
    with pytest.raises(ValueError, match="provider output"):
        quality.exercise()


def test_missing_cases_and_wrong_provider_block_release() -> None:
    baseline = quality.run("prompt-v1")
    candidate = quality.run("prompt-v2")
    with pytest.raises(ValueError, match="incomplete"):
        quality.gate(baseline, candidate[:-1], candidate[:-1])
    first = candidate[0]
    wrong = (
        replace(first, model=replace(first.model, model="unknown")),
        *candidate[1:],
    )
    with pytest.raises(ValueError, match="trace"):
        quality.gate(baseline, wrong, wrong)
