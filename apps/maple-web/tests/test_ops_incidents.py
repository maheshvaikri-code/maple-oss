import tempfile
import unittest
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch

from maple.observe import Event
from observe_scores import scorecard
from ops_incidents import WINDOW_MS, Incidents


def _report(end: int = 2 * WINDOW_MS) -> dict:
    event = Event(
        "org", "p", "e", "t", WINDOW_MS + 10, "model", "error", "a", model="m"
    )
    return scorecard([event], "org", end, WINDOW_MS)


def _scan(path: Path) -> int:
    return Incidents(path, "org").scan(_report())


class IncidentTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.store = Incidents(self.path, "org")

    def test_reject_invalid_metadata_atomically(self) -> None:
        report = _report()
        for bad in (
            {"tenant": "other"},
            {"window_ms": 1},
            {"groups": [None]},
            {"end_ms": False},
        ):
            with self.assertRaises(ValueError):
                self.store.scan(report | bad)
        bad_groups: list[dict[str, object]] = [
            {"name": "user content"},
            {"kind": "tool"},
            {"alerts": ["unknown"]},
            {"alerts": [[]]},
        ]
        for bad_group in bad_groups:
            report = _report()
            report["groups"].append(report["groups"][0] | bad_group)
            with self.assertRaises(ValueError):
                self.store.scan(report)
        self.assertEqual(self.store.list(), [])

    def test_private_directory_and_tenant_binding(self) -> None:
        self.store.scan(_report())
        with self.assertRaises(ValueError):
            Incidents(self.path, "other").list()
        database = self.path / "incidents.sqlite3"
        self.assertEqual(database.stat().st_mode & 0o777, 0o600)
        self.path.chmod(0o755)
        with self.assertRaises(ValueError):
            self.store.list()
        self.path.chmod(0o700)
        database.rename(self.path / "real")
        database.symlink_to(self.path / "real")
        with self.assertRaises(ValueError):
            self.store.list()

    def test_capacity_never_discards_history(self) -> None:
        with patch("ops_incidents._CAPACITY", 2):
            with self.assertRaises(ValueError):
                self.store.scan(_report())
            self.assertEqual(self.store.list(), [])
        self.store.scan(_report())
        row = self.store.list()[0]
        self.store.transition(row["id"], "acknowledge", "alice")
        self.store.transition(row["id"], "resolve", "bob")
        history = self.store.list()
        with patch("ops_incidents._CAPACITY", 3):
            self.assertEqual(self.store.scan(_report()), 0)
            with self.assertRaises(ValueError):
                self.store.scan(_report(2 * WINDOW_MS + 1))
        self.assertEqual(self.store.list(), history)

    def test_lifecycle_replay_and_recurrence(self) -> None:
        self.assertEqual(self.store.scan(_report()), 3)
        rows = self.store.list()
        self.assertEqual(
            {r["code"]: r["queue"] for r in rows},
            {
                "errors": "reliability",
                "pricing_missing": "billing",
                "usage_missing": "billing",
            },
        )
        key = rows[0]["id"]
        for args in (
            (key, "resolve", "bob"),
            (key, "acknowledge", "bad actor"),
            (key, "unknown", "bob"),
            ("a" * 32, "acknowledge", "bob"),
        ):
            with self.assertRaises(ValueError):
                self.store.transition(*args)
        self.assertEqual(self.store.list(), rows)
        self.store.transition(key, "acknowledge", "alice")
        self.assertEqual(self.store.scan(_report(2 * WINDOW_MS + 1)), 0)
        with self.assertRaises(ValueError):
            self.store.transition(key, "acknowledge", "bob")
        self.store.transition(key, "resolve", "bob")
        for delta in (0, 1):
            self.assertEqual(self.store.scan(_report(2 * WINDOW_MS + delta)), 0)
        self.assertEqual(self.store.scan(_report(2 * WINDOW_MS + 2)), 1)
        new, old, *_ = Incidents(self.path, "org").list()
        self.assertNotEqual(new["id"], key)
        self.assertEqual((new["state"], old["state"]), ("open", "resolved"))
        self.assertEqual((old["acknowledged_by"], old["resolved_by"]), ("alice", "bob"))
        self.assertLessEqual(old["opened_ms"], old["acknowledged_ms"])
        self.assertLessEqual(old["acknowledged_ms"], old["resolved_ms"])

    def test_quality_timing_and_insufficient(self) -> None:
        events = [
            Event(
                "org",
                "p",
                str(i),
                "t",
                i * WINDOW_MS // 3,
                "workflow",
                "ok",
                "a",
                duration_ms=1 if i < 3 else 99,
                score_bp=9000 if i < 3 else 1000,
            )
            for i in range(6)
        ]
        self.assertEqual(
            self.store.scan(scorecard(events[:4], "org", 2 * WINDOW_MS, WINDOW_MS)), 0
        )
        self.assertEqual(
            self.store.scan(scorecard(events, "org", 2 * WINDOW_MS, WINDOW_MS)), 2
        )
        self.assertEqual(
            {r["code"]: r["queue"] for r in self.store.list()},
            {"quality_drop": "quality", "p95_regression": "reliability"},
        )

    def test_two_processes_open_once(self) -> None:
        path = self.path / "fresh"
        path.mkdir(mode=0o700)
        with ProcessPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(_scan, [path] * 2)), [0, 3])
        self.assertEqual(len(Incidents(path, "org").list()), 3)
