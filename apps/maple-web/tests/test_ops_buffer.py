"""Replicated outbox invariants on a private temporary filesystem."""

import base64
import hashlib
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, patch

from maple.observe import Event, sign
from ops_buffer import Buffer

_EVENT = Event("org", "svc", "e", "trace", 0, "agent", "ok", "bot")
_KEY = bytes(range(32))
_TOKEN = "ab" * 32


class BufferTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)
        self.queue = self.open()

    def open(self) -> Buffer:
        return Buffer(self.path, "org", "svc", [1, 2])

    def test_pin_route_origin_and_key(self) -> None:
        for ports in ([], [1], [1, 1], [True, 2], [0, 2], [1, 65536], [2, 1]):
            with self.assertRaises(ValueError):
                Buffer(self.path, "org", "svc", ports)
        for event in (replace(_EVENT, tenant="other"), replace(_EVENT, producer="p")):
            with self.assertRaises(ValueError):
                Buffer(self.path, event.tenant, event.producer, [1, 2])
            with self.assertRaises(ValueError):
                self.queue.enqueue(event, _KEY)
        with self.assertRaises(ValueError):
            self.queue.enqueue(_EVENT, b"")
        self.assertEqual(self.queue.pending, 0)
        self.queue.enqueue(_EVENT, _KEY)
        with self.assertRaises(ValueError):
            self.open().enqueue(replace(_EVENT, event_id="b"), bytes(32))
        self.assertEqual(self.queue.pending, 1)

    @patch("ops_buffer._CAPACITY", 1)
    def test_capacity_and_replays(self) -> None:
        self.queue.enqueue(_EVENT, _KEY)
        self.open().enqueue(_EVENT, _KEY)
        with self.assertRaisesRegex(ValueError, "conflict"):
            self.queue.enqueue(replace(_EVENT, status="error"), _KEY)
        with self.assertRaisesRegex(ValueError, "full"):
            self.queue.enqueue(replace(_EVENT, event_id="b"), _KEY)
        self.assertEqual(self.open().pending, 1)

    @patch("ops_sender.send")
    def test_invalid_drain(self, send: Mock) -> None:
        for limit in (0, -1, True, 1001):
            with self.assertRaises(ValueError):
                self.queue.drain(_TOKEN, limit)
        with self.assertRaises(ValueError):
            self.queue.drain("bad")
        send.assert_not_called()

    @patch("ops_sender._post")
    def test_repair_order_after_restart(self, post: Mock) -> None:
        events = [replace(_EVENT, event_id=str(i)) for i in range(3)]
        for event in events:
            self.queue.enqueue(event, _KEY)
        batches = [sign([event], _KEY) for event in events]
        seen: dict[int, list[bytes]] = {1: [], 2: []}

        def reply(port: int, token: str, body: bytes) -> tuple[int, bytes]:
            batch = base64.b64decode(json.loads(body)["batch"])
            seen[port].append(batch)
            receipt = hashlib.sha256(batch).hexdigest()
            if port == 1 and len(seen[port]) == 2:
                receipt = "0" * 64
            return 200, json.dumps(dict(receipt=receipt, added=0)).encode()

        post.side_effect = reply
        self.assertEqual(
            self.queue.drain(_TOKEN, 2),
            dict(attempted=4, confirmed=3, failed=1, pending=2),
        )
        self.assertEqual(seen, {1: batches[:2], 2: batches[:2]})
        self.assertEqual(self.open().drain(_TOKEN)["pending"], 0)
        self.assertEqual(seen, {1: batches[:2] + batches[1:], 2: batches})
        raw = (self.path / "outbox.sqlite3").read_bytes()
        self.assertNotIn(_KEY, raw)
        self.assertNotIn(_TOKEN.encode(), raw)

    @patch("ops_sender.send")
    def test_no_write_lock_during_send(self, send: Mock) -> None:
        self.queue.enqueue(_EVENT, _KEY)

        def deliver(batch: bytes, token: str, ports: list[int]) -> dict[str, object]:
            self.open().enqueue(replace(_EVENT, event_id="b"), _KEY)
            return dict(added=1, receipt=hashlib.sha256(batch).hexdigest())

        send.side_effect = deliver
        self.assertEqual(self.queue.drain(_TOKEN, 1)["confirmed"], 2)
        self.assertEqual(self.queue.pending, 1)

    @patch("ops_sender._post")
    def test_impossible_receipt_does_not_confirm(self, post: Mock) -> None:
        self.queue.enqueue(_EVENT, _KEY)
        digest = hashlib.sha256(sign([_EVENT], _KEY)).hexdigest()
        post.return_value = 200, json.dumps(dict(added=2, receipt=digest)).encode()
        self.assertEqual(
            self.queue.drain(_TOKEN),
            dict(attempted=2, confirmed=0, failed=2, pending=1),
        )
        self.assertEqual(self.open().pending, 1)

    def test_missing_route_never_rebinds_pending_rows(self) -> None:
        self.queue.enqueue(_EVENT, _KEY)
        with closing(sqlite3.connect(self.path / "outbox.sqlite3")) as db, db:
            db.execute("DELETE FROM route WHERE id=1")
        with self.assertRaises(ValueError):
            Buffer(self.path, "other", "svc", [1, 2])

    def test_recheck_storage_permissions(self) -> None:
        db = self.path / "outbox.sqlite3"
        db.chmod(0o644)
        with self.assertRaises(ValueError):
            self.queue.enqueue(_EVENT, _KEY)
        db.chmod(0o600)
        self.path.chmod(0o755)
        with self.assertRaises(ValueError):
            self.open()
        self.path.chmod(0o700)
        self.assertEqual(self.queue.pending, 0)
