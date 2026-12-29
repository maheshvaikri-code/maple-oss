"""Only complete, stable local fixture results may enter qualification reports."""

from __future__ import annotations

import json
import os
from unittest.mock import Mock

import pytest

from tools import enterprise_acceptance as runner


class _Text(str):
    pass


_DELIVERY = dict(
    installation="source-only", connectors=3, nodes=3, manifest_sha256="a" * 64
)
_ARCHIVE = "verified" if os.name == "posix" else "unavailable"


@pytest.mark.parametrize(
    "name, outcome",
    [
        ("delivery", ["private"]),
        ("delivery", dict(_DELIVERY, private="unexpected")),
        ("delivery", dict(_DELIVERY, connectors=3.0)),
        ("delivery", dict(_DELIVERY, nodes=2)),
        ("delivery", dict(_DELIVERY, installation="private")),
        ("delivery", dict(_DELIVERY, installation=_Text("source-only"))),
        ("delivery", dict(_DELIVERY, manifest_sha256="A" * 64)),
        ("delivery", dict(_DELIVERY, manifest_sha256="a" * 63)),
        ("delivery", dict(_DELIVERY, manifest_sha256="a" * 64 + "\n")),
        ("delivery", dict(_DELIVERY, manifest_sha256="g" * 64)),
        ("review", dict(completed=True, refused=2, archive=_ARCHIVE)),
        (
            "review",
            dict(
                completed=1,
                refused=2,
                archive="unavailable" if os.name == "posix" else "verified",
            ),
        ),
        ("review", {_Text("completed"): 1, "refused": 2, "archive": _ARCHIVE}),
        ("lifecycle", dict(canary_runs=2, restored_runs=10)),
        ("lifecycle", dict(canary_runs=2, restored_runs=11, completed_runs=11)),
        (
            "quality",
            dict(
                baseline_passed=4,
                candidate_passed=4,
                replayed=4,
                fallback_calls=1,
                simulated_nusd=59,
            ),
        ),
    ],
)
def test_invalid_first_result_is_redacted(
    monkeypatch: pytest.MonkeyPatch, name: str, outcome: object
) -> None:
    check = Mock(return_value=outcome)
    monkeypatch.setattr(runner, "_CHECKS", {name: check})
    report = runner.qualify(1)
    assert report["passed"] is report["release_ready"] is False
    assert report["checks"] == {name: {"status": "failed", "completed": 0}}
    assert "private" not in json.dumps(report)
    check.assert_called_once_with()


def test_mutating_reused_result_cannot_hide_drift(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shared = _DELIVERY.copy()
    digests = iter(["a" * 64, "b" * 64])

    def exercise() -> dict[str, object]:
        shared["manifest_sha256"] = next(digests)
        return shared

    monkeypatch.setitem(runner._CHECKS, "delivery", exercise)
    report = runner.qualify(2)
    assert not report["passed"]
    assert report["checks"] == {"delivery": {"status": "failed", "completed": 1}}


@pytest.mark.parametrize("mode", ["source-only", "metadata-matched"])
def test_valid_evidence_is_detached(monkeypatch: pytest.MonkeyPatch, mode: str) -> None:
    shared = dict(_DELIVERY, installation=mode)
    monkeypatch.setitem(runner._CHECKS, "delivery", lambda: shared)
    report = runner.qualify(1)
    shared.clear()
    assert report["schema"] == "maple.local.qualification/1"
    assert report["passed"] and not report["release_ready"]
    assert report["checks"]["delivery"]["evidence"] == dict(
        _DELIVERY, installation=mode
    )


def test_incomplete_coverage_cannot_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delitem(runner._CHECKS, "quality")
    assert runner.qualify(1)["passed"] is False


def test_unknown_fixture_cannot_publish(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(runner, "_CHECKS", {"extra": lambda: {"private": "data"}})
    report = runner.qualify(1)
    assert report["passed"] is False
    assert report["checks"]["extra"]["status"] == "failed"
    assert "private" not in json.dumps(report)
