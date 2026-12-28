"""Private, tenant-pinned Observe projections for Studio operations."""

from __future__ import annotations

import json
import os
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from maple.observe import Event, Ledger, RateCard, usage
from tools._studio_telemetry import telemetry

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Observe needs POSIX")

NOW = 1_000_000
BASE = Event("lab", "node1", "root", "trace", NOW, "workflow", "ok", "worker")
MODEL = replace(BASE, kind="model", model="private-model", tool="private-tool")
PRICE = RateCard("price", 12, 50, 2, 3)


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "observe", "lab", capacity=100)


def test_window_and_forecast(ledger: Ledger) -> None:
    empty = telemetry(ledger, "lab", NOW)
    assert empty["events"] == empty["used"] == 0
    assert empty["traces"] == [] and not empty["traces_truncated"]
    for key in ("tokens", "cost_nusd", "minutes_left", "p95_ms"):
        assert empty[key] is None
    ledger.append(
        [
            replace(BASE, event_id="expired", timestamp_ms=NOW - 900000),
            replace(
                BASE,
                event_id="first",
                timestamp_ms=NOW - 899999,
                retries=2,
                status="error",
            ),
            BASE,
            replace(BASE, event_id="future", timestamp_ms=NOW + 1),
        ]
    )
    report = telemetry(ledger, "lab", NOW)
    assert (report["used"], report["capacity"], report["events"]) == (4, 100, 2)
    assert report["errors"] == 1 and report["retries"] == 2
    assert report["minutes_left"] == 720
    ledger.prune(NOW - 1, confirm=True)
    short = telemetry(ledger, "lab", NOW)
    assert short["used"] == 2 and short["events"] == 1
    assert short["partial"] and not report["partial"]
    assert short["minutes_left"] is None


def test_zero_missing_and_exact_charges(ledger: Ledger) -> None:
    ledger.append([usage(replace(MODEL, duration_ms=0), 0, 0, rates=PRICE)])
    result = telemetry(ledger, "lab", NOW)
    assert result["tokens"] == result["cost_nusd"] == "0"
    assert result["p95_ms"] == 0
    count = 2**60
    charged = usage(
        replace(MODEL, event_id="second"),
        count,
        4,
        cached_tokens=1,
        reasoning_tokens=2,
        rates=PRICE,
    )
    ledger.append([charged])
    result = telemetry(ledger, "lab", NOW)
    assert result["tokens"] == str(count + 4)
    assert result["cost_nusd"] == str(charged.cost_nusd)
    assert "private-" not in json.dumps(result)
    assert "price" not in json.dumps(result)
    ledger.append([usage(replace(MODEL, event_id="third"), 2, 3)])
    result = telemetry(ledger, "lab", NOW)
    assert result["tokens"] == str(count + 9) and result["cost_nusd"] is None
    ledger.append([replace(MODEL, event_id="missing")])
    result = telemetry(ledger, "lab", NOW)
    assert result["tokens"] is None and result["cost_nusd"] is None


def test_graph_links(ledger: Ledger) -> None:
    ledger.append(
        [
            BASE,
            replace(BASE, producer="node2", event_id="remote", parent_id="root"),
            replace(BASE, event_id="missing", parent_id="other"),
            replace(BASE, event_id="other", trace_id="unrelated"),
            replace(BASE, event_id="duplicate"),
            replace(BASE, event_id="duplicate", producer="node2"),
            replace(BASE, event_id="ambiguous", parent_id="duplicate"),
            replace(BASE, event_id="a", parent_id="b"),
            replace(BASE, event_id="b", parent_id="a"),
            replace(BASE, event_id="self", parent_id="self"),
            replace(BASE, event_id="descendant", parent_id="a"),
        ]
    )
    trace = next(
        t for t in telemetry(ledger, "lab", NOW)["traces"] if t["id"] == "trace"
    )
    links = {s["id"]: s["link"] for s in trace["spans"]}
    assert links == dict(
        root="root",
        remote="linked",
        missing="missing",
        duplicate="root",
        ambiguous="ambiguous",
        a="cycle",
        b="cycle",
        self="cycle",
        descendant="linked",
    )


def test_truncation_and_full_capacity(ledger: Ledger) -> None:
    ledger.append(
        [
            replace(
                BASE,
                event_id=str(i),
                trace_id=str(i) if i < 21 else "recent",
                timestamp_ms=NOW - 99 + i,
                status="error" if i == 21 else "ok",
            )
            for i in range(100)
        ]
    )
    result = telemetry(ledger, "lab", NOW)
    assert result["minutes_left"] == 0
    assert result["traces_truncated"] and len(result["traces"]) == 20
    latest = result["traces"][0]
    assert latest["id"] == "recent" and latest["truncated"] and latest["errors"] == 1
    assert [s["id"] for s in latest["spans"]] == [str(i) for i in range(60, 100)]
    assert telemetry(ledger, "lab", NOW) == result


@pytest.mark.parametrize("field", ["producer", "event_id", "tenant", "timestamp_ms"])
def test_wrong_tenant_or_substituted_row(
    ledger: Ledger, tmp_path: Path, field: str
) -> None:
    ledger.append([BASE])
    with pytest.raises(ValueError):
        telemetry(ledger, "other", NOW)
    payload = BASE.to_dict()
    payload[field] = NOW - 1 if field == "timestamp_ms" else "other"
    with sqlite3.connect(tmp_path / "observe") as db:
        db.execute("UPDATE events SET payload=?", (json.dumps(payload),))
    with pytest.raises(ValueError):
        telemetry(ledger, "lab", NOW)


@pytest.mark.parametrize("field", ["duration_ms", "retries"])
def test_unsafe_numbers(ledger: Ledger, field: str) -> None:
    ledger.append(
        [
            (
                replace(BASE, duration_ms=2**53)
                if field == "duration_ms"
                else replace(BASE, retries=2**53)
            )
        ]
    )
    with pytest.raises(ValueError):
        telemetry(ledger, "lab", NOW)


def test_duplicate_tenant_key(ledger: Ledger, tmp_path: Path) -> None:
    ledger.append([BASE])
    raw = '{"tenant":"other",' + json.dumps(BASE.to_dict())[1:]
    with sqlite3.connect(tmp_path / "observe") as db:
        db.execute("UPDATE events SET payload=?", (raw,))
    with pytest.raises(ValueError):
        telemetry(ledger, "lab", NOW)


def test_long_cycle_and_rounding(tmp_path: Path) -> None:
    tmp_path.chmod(0o700)
    ledger = Ledger(tmp_path / "history", "lab", capacity=2002)
    for start in (0, 1000):
        ledger.append(
            [
                replace(BASE, event_id=str(i), parent_id=str((i + 1) % 2000))
                for i in range(start, start + 1000)
            ]
        )
    result = telemetry(ledger, "lab", NOW)
    assert result["minutes_left"] == 1
    assert all(s["link"] == "cycle" for s in result["traces"][0]["spans"])


def test_eval_scores_and_usage_are_scoped_and_redacted(ledger: Ledger) -> None:
    ledger.append(
        [
            replace(BASE, score_bp=0, workflow="audit"),
            replace(MODEL, event_id="model", workflow="audit", score_bp=9000),
        ]
    )
    result = telemetry(ledger, "lab", NOW)["evaluations"]
    for dimension in ("agent", "workflow"):
        row = result[dimension][0]
        assert row["quality_bp"] == 4500
        assert row["scored"] == 2
        assert row["tokens"] is None and row["cost_nusd"] is None
        assert row["missing_rates"] == 1
    assert "private-" not in json.dumps(result)
