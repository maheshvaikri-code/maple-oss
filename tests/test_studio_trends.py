"""Private Studio trends over a real local Observe ledger."""

import json
import os
import sqlite3
from dataclasses import replace
from pathlib import Path

import pytest

from maple.observe import Event, Ledger, RateCard, usage
from tools._studio_trends import trends

pytestmark = pytest.mark.skipif(os.name != "posix", reason="Observe needs POSIX")
NOW = 4_000_000_000
BASE = Event(
    "lab",
    "private-source",
    "private-id",
    "private-trace",
    NOW,
    "model",
    "ok",
    "worker",
    model="private-model",
    workflow="flow",
)
QUERY = {"range": "1h"}


@pytest.fixture
def ledger(tmp_path: Path) -> Ledger:
    tmp_path.chmod(0o700)
    return Ledger(tmp_path / "observe", "lab")


@pytest.mark.parametrize(
    "body",
    [
        None,
        {},
        [],
        {"range": []},
        {"range": "all"},
        dict(QUERY, tenant="lab"),
        dict(QUERY, workflow=""),
        dict(QUERY, agent=None),
        dict(QUERY, agent="*"),
    ],
)
def test_strict_request(ledger: Ledger, body: object) -> None:
    with pytest.raises(ValueError):
        trends(ledger, "lab", NOW, body)


def test_scope_and_integrity_before_filters(ledger: Ledger, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        trends(ledger, "wrong", NOW, QUERY)
    ledger.append([BASE])
    with sqlite3.connect(tmp_path / "observe") as db:
        db.execute(
            "UPDATE events SET payload=?",
            (json.dumps(replace(BASE, tenant="other").to_dict()),),
        )
    with pytest.raises(ValueError):
        trends(ledger, "lab", NOW, dict(QUERY, agent="absent"))


@pytest.mark.parametrize(
    "preset,count,width",
    [
        ("1h", 12, 300000),
        ("24h", 24, 3600000),
        ("7d", 7, 86400000),
        ("30d", 30, 86400000),
    ],
)
def test_edges(ledger: Ledger, preset: str, count: int, width: int) -> None:
    start = NOW - count * width
    ledger.append(
        [
            replace(BASE, event_id=f"id{i}", timestamp_ms=at)
            for i, at in enumerate(
                (start, start + 1, start + width, start + width + 1, NOW, NOW + 1)
            )
        ]
    )
    before = ledger.read()
    report = trends(ledger, "lab", NOW, {"range": preset})
    assert ledger.read() == before
    assert report["total"]["count"] == 4
    buckets = report["buckets"]
    assert [b["end_ms"] for b in buckets] == list(range(start + width, NOW + 1, width))
    assert [b["count"] for b in buckets] == [2, 1] + [0] * (count - 3) + [1]
    assert all(
        buckets[2][key] is None
        for key in ("tokens", "cost_nusd", "quality_bp", "p95_ms")
    )
    assert "private-" not in json.dumps(report)


def test_coverage_filters_precision_and_retention(ledger: Ledger) -> None:
    charge = usage(
        replace(BASE, score_bp=0, duration_ms=2**61 + 1),
        2**62,
        3,
        rates=RateCard("rates", 2**60, 1, 0, 0),
    )
    ledger.append(
        [
            charge,
            replace(BASE, event_id="other", agent="Worker"),
            usage(
                replace(
                    BASE,
                    event_id="early",
                    workflow="another",
                    timestamp_ms=NOW - 300000,
                ),
                0,
                0,
            ),
        ]
    )
    ledger.prune(NOW - 300000, confirm=True)
    report = trends(ledger, "lab", NOW, QUERY)
    assert report["floor_ms"] == NOW - 300000
    prior, current = report["buckets"][-2:]
    assert prior["partial"] and not current["partial"]
    assert prior["tokens"] == "0" and prior["cost_nusd"] is None
    assert (
        current["model_calls"] == 2
        and current["usage_known"] == 1
        and current["unpriced"] == 1
    )
    assert current["tokens"] is None and current["cost_nusd"] is None
    result = trends(ledger, "lab", NOW, dict(QUERY, agent="worker", workflow="flow"))[
        "total"
    ]
    assert result["count"] == result["scored"] == result["timed"] == 1
    assert result["quality_bp"] == 0
    assert result["tokens"] == str(2**62 + 3)
    assert result["cost_nusd"] == str(2**122 + 3)
    assert result["p95_ms"] == str(2**61 + 1)
    assert (
        trends(ledger, "lab", NOW, dict(QUERY, workflow="missing"))["total"]["count"]
        == 0
    )


@pytest.mark.parametrize(
    "payload", ["x" * 8193, "{}", '{"version":1,"version":1}', b"invalid"]
)
def test_corrupt_payload(ledger: Ledger, tmp_path: Path, payload: str | bytes) -> None:
    ledger.append([BASE])
    with sqlite3.connect(tmp_path / "observe") as db:
        db.execute("UPDATE events SET payload=?", (payload,))
    with pytest.raises(ValueError):
        trends(ledger, "lab", NOW, QUERY)
