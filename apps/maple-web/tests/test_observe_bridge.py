"""Boundary checks for the Phase 7 browser report."""

import json
import unittest
from typing import Any

from maple.observe import Event

from observe_bridge import web_events


def trace(index: int = 0) -> dict[str, Any]:
    return {
        "id": f"aa112233-4455-4677-8899-{index:012x}",
        "workflow": "comparison",
        "status": "miss",
        "startedMs": 100,
        "durationMs": 11.5,
        "grade": "pass",
        "spans": [
            dict(agent=name, grade="pass", durationMs=3.1)
            for name in ("cost", "delivery", "policy")
        ],
    }


def report(*traces: dict[str, Any]) -> dict[str, Any]:
    return {
        "version": 1,
        "producer": "maple-web",
        "traces": traces,
        "metrics": dict(
            total=1,
            failures=0,
            cancelled=0,
            evaluated=1,
            mismatches=0,
            p50Ms=11.5,
            p95Ms=11.5,
        ),
    }


def events(value: object) -> list[Event]:
    return web_events(json.dumps(value, indent=2).encode(), "team", "laptop")


class BridgeTests(unittest.TestCase):
    def test_invalid_envelope(self) -> None:
        raw = json.dumps(report(trace())).encode()
        for data in (
            b"\xff",
            b"[",
            b"[" * 5000,
            b" " * 65536 + raw,
            raw.replace(b'"agent":', b'"agent":"unknown","agent":'),
            raw.replace(b"11.5", b"1e900"),
            raw.replace(b"11.5", b"NaN"),
        ):
            with self.subTest(size=len(data)), self.assertRaises(ValueError):
                web_events(data, "team", "laptop")

    def test_report_shape(self) -> None:
        valid = report(trace())
        value: object
        for value in (
            None,
            report(),
            report(trace(), trace()),
            report(*(trace(i) for i in range(51))),
            dict(valid, version=True),
            dict(valid, producer="other"),
            dict(valid, payload="text"),
            dict(valid, metrics={}),
            *(
                dict(valid, metrics=dict(valid["metrics"], **change))
                for change in (
                    {"total": True},
                    {"failures": -1},
                    {"p95Ms": "2"},
                    {"text": 0},
                )
            ),
        ):
            with self.assertRaises(ValueError):
                events(value)

    def test_reject_impossible_traces(self) -> None:
        valid = trace()
        spans = valid["spans"]
        for changes in (
            dict(id="other"),
            dict(id=valid["id"].upper()),
            dict(workflow="other"),
            dict(status="review"),
            dict(status="failed"),
            dict(startedMs=True),
            dict(startedMs=-1),
            dict(durationMs=None),
            dict(durationMs=2**53),
            dict(grade=[]),
            dict(spans={}),
            dict(spans=spans[::-1]),
            dict(text="x"),
            *(
                dict(spans=[dict(spans[0], **change), *spans[1:]])
                for change in (
                    dict(grade="mismatch"),
                    dict(durationMs=None),
                    dict(durationMs=False),
                    dict(durationMs=-1),
                    dict(task="x"),
                    dict(agent="policy"),
                )
            ),
        ):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                events(report(dict(valid, **changes)))

    def test_rollups_ignored_and_replay_stable(self) -> None:
        item = trace()
        item["grade"] = "mismatch"  # Wrong winner despite correct checks.
        data = report(item)
        original = events(data)
        data["metrics"].update(total=49, failures=20, p50Ms=4)
        self.assertEqual(events(data), original)
        root, *children = original
        self.assertEqual(
            (root.event_id, root.status, root.score_bp, root.duration_ms),
            (item["id"] + ":workflow", "miss", 0, 12),
        )
        self.assertEqual([e.agent for e in children], ["cost", "delivery", "policy"])
        for event in original:
            self.assertEqual(
                (
                    event.tenant,
                    event.producer,
                    event.timestamp_ms,
                    event.trace_id,
                    event.workflow,
                ),
                ("team", "laptop", 100, item["id"], "comparison"),
            )
        for child in children:
            self.assertEqual(child.parent_id, root.event_id)
            self.assertEqual(child.event_id, item["id"] + ":" + child.agent)
            self.assertEqual(
                (child.kind, child.status, child.score_bp, child.duration_ms),
                ("agent", "ok", 10000, 3),
            )
        self.assertEqual(len(events(report(*(trace(i) for i in range(50))))), 200)

    def test_summary_requires_consistent_grade(self) -> None:
        item: dict[str, Any] = dict(
            trace(),
            workflow="summary",
            status="ok",
            grade="mismatch",
            spans=[
                dict(agent=a, grade="pass", durationMs=None) for a in ("sum", "bounds")
            ],
        )
        with self.assertRaises(ValueError):
            events(report(item))
        item["spans"][0]["grade"] = "mismatch"
        rows = events(report(item))
        self.assertEqual([e.score_bp for e in rows], [0, 0, 10000])
        self.assertIsNone(rows[1].duration_ms)

    def test_unscored(self) -> None:
        item: dict[str, Any] = dict(
            trace(), workflow="classification", grade="unscored", spans=[]
        )
        for status, expected in (
            ("failed", "error"),
            ("timeout", "error"),
            ("cancelled", "cancelled"),
        ):
            (root,) = events(report(dict(item, status=status)))
            self.assertEqual(root.status, expected)
            self.assertIsNone(root.score_bp)
        for agent in ("wasm", "webgpu"):
            span = dict(agent=agent, grade="unscored", durationMs=None)
            root, child = events(report(dict(item, status="review", spans=[span])))
            self.assertEqual(root.status, "miss")
            self.assertIsNone(child.score_bp)
            self.assertIsNone(child.duration_ms)
            with self.assertRaises(ValueError):
                events(
                    report(dict(item, status="ok", spans=[dict(span, grade="pass")]))
                )
