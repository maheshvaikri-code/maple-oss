"""Exercise the same entry point operators use, including exit codes."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from maple.observe import Ledger

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private POSIX ledger")
ROOT = Path(__file__).resolve().parents[2]


def run(db: Path, *args: str, code: int = 0) -> str:
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "maple.observe",
            "--db",
            str(db),
            "--tenant",
            "demo",
            *args,
        ],
        capture_output=True,
        text=True,
        timeout=15,
    )
    assert p.returncode == code, (p.stdout, p.stderr)
    assert "Traceback" not in p.stderr
    return p.stdout


def test_report_and_regression(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    assert run(db, "report", code=2) == ""
    assert not db.exists()
    run(db, "demo")
    assert json.loads(run(db, "demo"))["added"] == 0
    assert "MAPLE Observe" in run(db, "report", "--format", "html")
    assert "maple_observe_count" in run(db, "report", "--format", "prometheus")
    assert json.loads(run(db, "trace", "demo-1"))[0]["trace_id"] == "demo-1"
    run(db, "check", code=2)
    run(db, "check", "--min-count", "1000", code=1)
    args = ("--kind", "eval", "--start-ms", "2000", "--end-ms", "3000", "--baseline")
    run(db, "check", *args, "--max-quality-drop-bp", "500", code=1)
    run(db, "check", *args, "--max-quality-drop-bp", "2000")
    run(db, "check", "--kind", "eval", "--max-cost-nusd", "100", code=1)
    run(db, "check", "--kind", "agent", "--min-quality-bp", "1", code=1)
    run(db, "report", "--baseline", code=2)
    run(db, "check", "--max-quality-drop-bp", "10", code=2)
    run(db, "report", "--start-ms", "100", "--end-ms", "100", code=2)


def test_exchange_restore_and_retention(tmp_path: Path) -> None:
    db = tmp_path / "test.db"
    dst = tmp_path / "copy.db"
    snapshot = tmp_path / "backup.db"
    key = tmp_path / "key"
    key.write_bytes(os.urandom(32))
    key.chmod(0o644)
    args = (str(tmp_path / "bundle"), "--producer", "example", "--key-file", str(key))
    run(db, "demo")
    run(db, "export", *args, code=2)
    key.chmod(0o600)
    run(db, "export", *args)
    run(db, "export", *args, code=2)
    run(dst, "ingest", *args)
    assert json.loads(run(dst, "ingest", *args))["added"] == 0
    assert Ledger(db, "demo").read() == Ledger(dst, "demo").read()
    run(dst, "backup", str(snapshot))
    run(dst, "backup", str(snapshot), code=2)
    prune = ("prune", "--before-ms", "2000")
    run(dst, *prune)
    assert Ledger(dst, "demo").floor_ms == 0
    run(dst, *prune, "--confirm")
    assert Ledger(dst, "demo").floor_ms == 2000
    run(dst, "ingest", *args, code=2)
    run(dst, "report", "--start-ms", "20", code=2)
    assert Ledger(snapshot, "demo").read() == Ledger(db, "demo").read()


def test_bot_privacy(tmp_path: Path) -> None:
    db = tmp_path / "bot.db"
    source = tmp_path / "confidential.txt"
    source.write_text("Sensitive phrase", encoding="utf-8")
    p = subprocess.run(
        [
            sys.executable,
            "-m",
            "maple_bot",
            str(source),
            "--observe",
            str(db),
            "--tenant",
            "demo",
        ],
        env={
            **os.environ,
            "PYTHONPATH": os.pathsep.join(
                map(str, (ROOT, ROOT / "apps/maple-bot/src"))
            ),
        },
        input=b"Sensitive\nmissingword\n/quit\n",
        capture_output=True,
        timeout=15,
    )
    assert p.returncode == 0 and b"Sensitive" in p.stdout
    rows = Ledger(db, "demo").read()
    assert sorted(row.status for row in rows) == ["miss", "ok"]
    assert all(row.kind == "bot" and row.duration_ms is not None for row in rows)
    assert all(
        word not in db.read_bytes()
        for word in (b"confidential", b"Sensitive", b"missingword")
    )


def test_agent_goal_with_real_stream(tmp_path: Path) -> None:
    from unittest.mock import Mock, patch

    from maple import AutonomousAgent, AutonomousConfig, Config, LLMConfig, Result
    from maple.autonomy.events import EventStream
    from maple.llm.types import LLMResponse, TokenUsage
    from maple.observe import AgentObserver, RateCard, summarize

    ledger = Ledger(tmp_path / "agent.db", "demo")
    stream = EventStream()
    observer = AgentObserver(
        ledger, "work", model="script", rates=RateCard("test", 2, 3, 2, 3)
    )
    stream.subscribe(observer).unwrap()
    provider = Mock()
    with patch(
        "maple.autonomy.agent.LLMProviderRegistry.create",
        return_value=Result.ok(provider),
    ):
        agent = AutonomousAgent(
            Config(agent_id="testing", broker_url="memory://observe"),
            AutonomousConfig(llm=LLMConfig(provider="mock", model="script")),
        )
    agent.set_event_stream(stream)
    provider.complete.return_value = Result.ok(
        LLMResponse(
            content="private-reply",
            finish_reason="stop",
            usage=TokenUsage(prompt_tokens=5, completion_tokens=3, total_tokens=8),
        )
    )
    result = agent.pursue_goal("private-request").unwrap()
    assert result.status == "completed"
    events = ledger.read()
    assert observer.failures == 0 and len(events) == 2
    assert "private" not in repr(events)
    assert summarize(events)["cost_nusd"] == 19


def test_gate_counts_evidence_not_just_rows(tmp_path: Path) -> None:
    from maple.observe import Event

    db = tmp_path / "checks"
    Ledger(db, "demo").append(
        [
            Event(
                "demo",
                "one",
                str(i),
                "test",
                i,
                "eval",
                "ok",
                "test",
                duration_ms=1 if i % 2 else None,
                score_bp=10000 if i % 2 else None,
            )
            for i in range(4)
        ]
    )
    result = json.loads(
        run(
            db,
            "check",
            "--min-count",
            "2",
            "--start-ms",
            "2",
            "--end-ms",
            "4",
            "--baseline",
            "--max-quality-drop-bp",
            "100",
            "--max-p95-ms",
            "10",
            code=1,
        )
    )
    assert set(result["alerts"]) == {
        "scored_sample_low",
        "timed_sample_low",
        "baseline_scored_sample_low",
    }
