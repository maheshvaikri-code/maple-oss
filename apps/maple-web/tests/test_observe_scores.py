"""Boundary, coverage and isolation tests for the tenant scorecard."""

import unittest
from dataclasses import replace

from maple.observe import Event, RateCard, usage
from observe_scores import scorecard

ROW = Event("org", "svc", "e", "t", 10, "agent", "ok", "a", workflow="w")


def report(*events: Event) -> dict:
    return scorecard(list(events), "org", 30, 10)


class ScorecardTests(unittest.TestCase):
    def test_rejects_wrong_scope_or_unbounded_input(self):
        for event in (
            replace(ROW, tenant="other"),
            replace(ROW, timestamp_ms=9),
            replace(ROW, timestamp_ms=30),
        ):
            with self.assertRaises(ValueError):
                report(ROW, event)
        for end, window in (
            (19, 10),
            (30, 0),
            (30, True),
            (30.0, 10),
            (10**16, 1),
            (10**10, 604800001),
        ):
            with self.assertRaises(ValueError):
                scorecard([], "org", end, window)
        with self.assertRaises(ValueError):
            scorecard([], "", 30, 10)
        with self.assertRaises(ValueError):
            scorecard([ROW] * 100001, "org", 30, 10)
        with self.assertRaises(ValueError):
            report(*(replace(ROW, agent=str(i)) for i in range(1001)))

    def test_adjacent_windows_and_separate_dimensions(self):
        result = report(
            ROW,
            replace(
                ROW, event_id="w", timestamp_ms=19, kind="workflow", score_bp=10000
            ),
            replace(ROW, event_id="a", timestamp_ms=20, status="error", score_bp=0),
            replace(ROW, event_id="m", timestamp_ms=29, kind="model", model="a"),
            replace(ROW, event_id="r", kind="retrieval"),
        )
        groups = {(g["kind"], g["name"]): g for g in result["groups"]}
        self.assertEqual(
            set(groups), {("workflow", "w"), ("agent", "a"), ("model", "a")}
        )
        workflow = groups["workflow", "w"]
        self.assertEqual(workflow["current"]["count"], 0)
        self.assertEqual(workflow["previous"]["quality_bp"], 10000)
        agent = groups["agent", "a"]
        self.assertEqual(agent["previous"]["count"], 1)
        self.assertEqual(agent["current"]["count"], 1)
        self.assertEqual(agent["current"]["quality_bp"], 0)
        self.assertIsNone(agent["previous"]["quality_bp"])
        self.assertIn("errors", agent["alerts"])
        self.assertEqual(groups["model", "a"]["current"]["count"], 1)
        self.assertEqual(len(result["recent"]), 5)

    def test_thresholds_use_observed_samples_independently(self):
        def alerts(old, new, score):
            previous = [
                replace(ROW, event_id=f"b{i}", duration_ms=old, score_bp=10000)
                for i in range(3)
            ]
            current = [
                replace(
                    ROW,
                    event_id=f"c{i}",
                    timestamp_ms=20,
                    duration_ms=new,
                    score_bp=score,
                )
                for i in range(3)
            ]
            return report(*previous, *current)["groups"][0]["alerts"]

        self.assertEqual(alerts(40, 50, 9500), [])
        self.assertEqual(alerts(20, 29, 9500), [])
        self.assertCountEqual(alerts(20, 30, 9499), ["p95_regression", "quality_drop"])
        self.assertEqual(
            alerts(0, 10, None), ["p95_regression", "insufficient_current_quality"]
        )
        self.assertEqual(
            alerts(None, 100, 0), ["insufficient_baseline_timing", "quality_drop"]
        )

    def test_model_missing_coverage_and_exact_charges(self):
        model = replace(ROW, kind="model", model="m", timestamp_ms=20)
        full = usage(model, 2**63 - 1, 0, rates=RateCard("r", 3, 1, 0, 0))
        metrics = report(full)["groups"][0]["current"]
        self.assertEqual(metrics["prompt_tokens"], str(2**63 - 1))
        self.assertEqual(metrics["completion_tokens"], "0")
        self.assertEqual(metrics["cost_nusd"], str((2**63 - 1) * 3))
        missing = report(full, replace(model, event_id="other"))["groups"][0]
        self.assertEqual(missing["current"]["usage_known"], 1)
        self.assertIsNone(missing["current"]["prompt_tokens"])
        self.assertIsNone(missing["current"]["cost_nusd"])
        self.assertIn("usage_missing", missing["alerts"])
        self.assertIn("pricing_missing", missing["alerts"])
        unpriced = report(usage(model, 1, 2))["groups"][0]
        self.assertNotIn("usage_missing", unpriced["alerts"])
        self.assertIn("pricing_missing", unpriced["alerts"])

    def test_only_audit_metadata_is_limited(self):
        rows = [
            replace(ROW, event_id=str(i), trace_id=str(i), timestamp_ms=i)
            for i in range(51)
        ]
        result = scorecard(rows, "org", 60, 30)
        recent = result["recent"]
        self.assertEqual([e["timestamp_ms"] for e in recent], list(range(50, 0, -1)))
        self.assertEqual(
            set(recent[0]),
            {"trace_id", "producer", "agent", "kind", "status", "timestamp_ms"},
        )
        self.assertEqual(result["groups"][0]["previous"]["count"], 30)
        self.assertEqual(result, scorecard(rows[::-1], "org", 60, 30))

    def test_explicit_evaluation_keeps_unscored_agent_separate(self):
        result = report(
            ROW,
            replace(ROW, kind="eval", timestamp_ms=20, event_id="ev", score_bp=5000),
        )
        agent, evaluation = result["groups"]
        self.assertEqual(evaluation["kind"], "eval")
        self.assertEqual(evaluation["name"], "a")
        self.assertEqual(evaluation["current"]["quality_bp"], 5000)
        self.assertEqual(
            evaluation["alerts"],
            ["insufficient_baseline_quality", "insufficient_current_quality"],
        )
        self.assertEqual(
            agent["alerts"],
            ["insufficient_baseline_timing", "insufficient_current_timing"],
        )
