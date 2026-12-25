"""Local controller qualification using isolated owner-only directories."""

import json
import os
import secrets
import tempfile
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import enterprise
from maple.observe import Event, Ledger, sign


class EnterpriseTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.key = secrets.token_bytes(32)
        for tenant in ["north", "south"]:
            directory = self.root / tenant
            directory.mkdir(mode=0o700)
            self.private(
                directory / "desk.key",
                self.key if tenant == "north" else secrets.token_bytes(32),
            )
            self.private(directory / "bot.key", secrets.token_bytes(32))
            Ledger(directory / "events.db", tenant)
        self.now = int(time.time() * 1000) - 100
        self.event = Event(
            "north",
            "desk",
            "event",
            "trace",
            self.now,
            "workflow",
            "ok",
            "coord",
            workflow="orders",
            duration_ms=10,
            score_bp=10000,
        )
        self.batch = self.root / "signed"
        self.private(self.batch, sign([self.event], self.key))

    @staticmethod
    def private(path, data):
        path.touch(mode=0o600)
        path.write_bytes(data)

    def test_restart_replay_conflict_and_origin(self):
        collect = enterprise.collect
        self.assertEqual(collect(self.root, "north", "desk", self.batch), 1)
        self.assertEqual(collect(self.root, "north", "desk", self.batch), 0)
        for tenant, producer in [
            ("south", "desk"),
            ("north", "bot"),
            ("../north", "desk"),
            ("north", "../desk"),
            ("North", "desk"),
        ]:
            with self.assertRaises(ValueError):
                collect(self.root, tenant, producer, self.batch)
        from dataclasses import replace

        self.batch.write_bytes(
            sign(
                [replace(self.event, event_id="new"), replace(self.event, score_bp=0)],
                self.key,
            )
        )
        with self.assertRaises(ValueError):
            collect(self.root, "north", "desk", self.batch)
        db = Ledger(self.root / "north" / "events.db", "north")
        self.assertEqual(db.read(), [self.event])
        self.batch.write_bytes(b"unsigned")
        with self.assertRaises(ValueError):
            collect(self.root, "north", "desk", self.batch)
        self.assertFalse(Ledger(self.root / "south" / "events.db", "south").read())

    def test_private_paths(self):
        for path in [
            self.batch,
            self.root / "north" / "desk.key",
            self.root / "north",
            self.root,
        ]:
            original = path.stat().st_mode
            path.chmod(original | 0o044)
            try:
                with self.assertRaises(ValueError):
                    enterprise.collect(self.root, "north", "desk", self.batch)
            finally:
                path.chmod(original)
        os.symlink(self.root / "north", self.root / "alias")
        with self.assertRaises(ValueError):
            enterprise.collect(self.root, "alias", "desk", self.batch)

    def test_read_only_scope_and_expiry(self):
        enterprise.collect(self.root, "north", "desk", self.batch)
        sessions = self.root / "sessions"
        with patch("enterprise.monotonic", return_value=100) as clock, patch(
            "enterprise.time_ns", return_value=(self.now + 100) * 1_000_000
        ) as wall:
            server = enterprise.console(
                self.root, ["north", "south"], sessions, port=0, ttl=10
            )
            self.addCleanup(server.server_close)
            thread = Thread(target=server.serve_forever, args=(0.01,))
            thread.start()
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            host = f"127.0.0.1:{server.server_port}"

            def request(tenant, body=None, path="/api/score", origin=None):
                key = (sessions / f"{tenant}.token").read_text().strip()
                conn = HTTPConnection(host, timeout=3)
                try:
                    conn.request(
                        "POST",
                        path,
                        json.dumps({"hours": 24} if body is None else body),
                        {
                            "Authorization": "Bearer " + key,
                            "Content-Type": "application/json",
                            "Origin": origin or "http://" + host,
                        },
                    )
                    response = conn.getresponse()
                    raw = response.read()
                    self.assertNotIn(key.encode(), raw)
                    self.assertEqual(response.getheader("Cache-Control"), "no-store")
                    return response.status, json.loads(raw)
                finally:
                    conn.close()

            with patch(
                "enterprise.secrets.compare_digest", wraps=secrets.compare_digest
            ) as compare:
                status, north = request("north")
                self.assertEqual(
                    compare.call_count, 4
                )  # both readers before and after parsing

            self.assertEqual(status, 200)
            self.assertEqual(north["recent"][0]["trace_id"], "trace")
            self.assertEqual(north["expires_in_ms"], 10000)
            self.assertEqual(request("south")[1]["recent"], [])
            for invalid in [
                {"hours": True},
                {"hours": 7},
                {"hours": 1, "tenant": "north"},
                {},
            ]:
                self.assertEqual(request("south", invalid)[0], 400)
            self.assertEqual(request("north", path="/api/ingest")[0], 404)
            self.assertEqual(request("north", origin="http://other.invalid")[0], 403)
            wall.return_value -= 5_000_000_000
            clock.return_value = 110
            self.assertEqual(request("north")[0], 401)
            self.assertEqual(request("south")[0], 401)
