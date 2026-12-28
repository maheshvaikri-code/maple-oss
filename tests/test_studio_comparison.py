"""Observe comparison uses retained evidence only."""

import json
import os
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from maple.observe import Event, Ledger, RateCard, usage
from tools._studio_comparison import compare_windows

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Observe needs POSIX")
NOW = 2_000_000
BASE = Event(
    "lab",
    "private-node",
    "private-id",
    "private-trace",
    NOW,
    "model",
    "ok",
    "worker",
    workflow="flow",
    model="private-model",
    tool="private-tool",
)


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "observe", "lab")


def test_windows_and_precision(ledger: Ledger) -> None:
    charge = usage(
        replace(BASE, score_bp=0, duration_ms=0),
        2**60,
        1,
        rates=RateCard("private-rate", 12, 50, 2, 3),
    )
    ledger.append(
        [
            charge,
            replace(BASE, event_id="before", timestamp_ms=NOW - 900000, score_bp=9800),
            replace(BASE, event_id="old", timestamp_ms=NOW - 1800000),
            replace(BASE, event_id="first", timestamp_ms=NOW - 1799999),
            replace(BASE, event_id="future", timestamp_ms=NOW + 1),
        ]
    )
    before = ledger.read()
    report = compare_windows(ledger, "lab", NOW)
    assert ledger.read() == before
    assert report["previous"]["count"] == 2
    assert report["previous"]["tokens"] is None
    assert report["current"]["count"] == 1
    assert report["current"]["tokens"] == str(2**60 + 1)
    assert report["current"]["cost_nusd"] == str(charge.cost_nusd)
    assert report["current"]["p95_ms"] == "0"
    assert report["alerts"] == ["quality_drop"]
    assert report["agent"][0]["current"]["quality_bp"] == 0
    assert report["workflow"][0]["previous"]["quality_bp"] == 9800
    assert "private-" not in json.dumps(report)


def test_empty_partial_and_groups(ledger: Ledger) -> None:
    empty = compare_windows(ledger, "lab", NOW)
    assert empty["current"]["count"] == 0
    assert empty["current"]["quality_bp"] is None
    assert empty["alerts"] == ["quality_missing", "baseline_missing"]
    ledger.append([replace(BASE, event_id=f"id{i}", agent=f"a{i}") for i in range(21)])
    ledger.prune(NOW - 900000, confirm=True)
    report = compare_windows(ledger, "lab", NOW)
    assert report["previous"]["partial"] and not report["current"]["partial"]
    assert report["current"]["count"] == 21
    assert len(report["agent"]) == 20 and report["agent_total"] == 21
    assert report["agent"][0]["previous"] is None
    assert report["alerts"] == []


def test_tenant_and_payload(ledger: Ledger, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        compare_windows(ledger, "other", NOW)
    ledger.append([BASE])
    with sqlite3.connect(tmp_path / "observe") as db:
        db.execute("UPDATE events SET timestamp_ms=timestamp_ms-1")
    with pytest.raises(ValueError):
        compare_windows(ledger, "lab", NOW)
