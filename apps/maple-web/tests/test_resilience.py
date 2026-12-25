"""Independent collector databases and restartable producer integration."""

import json
import secrets
import subprocess
import sys
import tempfile
import time
import unittest
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from threading import Thread

from maple.observe import Event, Ledger
from ops import issue, serve
from ops_buffer import Buffer


@contextmanager
def collector(root, port=0):
    with serve(root, [root / "sensor"], port) as server:
        thread = Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        try:
            yield server.server_port
        finally:
            server.shutdown()
            thread.join()


class ReplicaTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.a, self.b = self.root / "a", self.root / "b"
        self.key = secrets.token_bytes(32)
        self.spool = self.root / "queue"
        self.spool.mkdir(mode=0o700)
        for root in (self.a, self.b):
            root.mkdir(mode=0o700)
            tenant = root / "north"
            tenant.mkdir(mode=0o700)
            path = tenant / "sensor.key"
            path.touch(mode=0o600)
            path.write_bytes(self.key)
            Ledger(tenant / "events.db", "north")
        issue(self.a, "north", "sensor", "producer", self.a / "sensor", 600)
        grant = self.b / "sensor"
        grant.touch(mode=0o600)
        grant.write_bytes((self.a / "sensor").read_bytes())
        self.token = json.loads(grant.read_bytes())["token"]
        self.event = Event(
            "north",
            "sensor",
            "evt",
            "trace",
            time.time_ns() // 1000000 - 1000,
            "agent",
            "ok",
            "cost",
        )

    def rows(self, root):
        return Ledger(root / "north" / "events.db", "north").read()

    def test_restart_repair_and_replay(self):
        with collector(self.b) as b:
            with collector(self.a) as a:

                def queue():
                    return Buffer(self.spool, "north", "sensor", [a, b])

                events = [replace(self.event, event_id=f"row{i:03}") for i in range(50)]
                for event in events:
                    queue().enqueue(event, self.key)
                queue().drain(self.token, 10)
                self.assertEqual(queue().pending, 40)
            queue().drain(self.token, 50)
            self.assertEqual(self.rows(self.a), events[:10])
            self.assertEqual(self.rows(self.b), events)
            self.assertEqual(queue().pending, 40)
            with collector(self.a, a):
                queue().drain(self.token, 50)
                self.assertEqual(queue().pending, 0)
                queue().enqueue(events[0], self.key)
                queue().drain(self.token)
                self.assertEqual(queue().pending, 0)
                for root in (self.a, self.b):
                    self.assertEqual(self.rows(root), events)
                queue().enqueue(replace(events[0], agent="changed"), self.key)
                queue().drain(self.token)
                self.assertEqual(queue().pending, 1)
                for root in (self.a, self.b):
                    self.assertEqual(self.rows(root), events)

    def test_offline_cli_and_restart(self):
        with collector(self.a) as a, collector(self.b) as b:

            def run(command, *options, data=b""):
                return subprocess.run(
                    [
                        sys.executable,
                        str(Path(__file__).resolve().parents[1] / "resilience.py"),
                        command,
                        "--directory",
                        self.spool,
                        "--tenant",
                        "north",
                        "--producer",
                        "sensor",
                        "--port",
                        str(a),
                        "--port",
                        str(b),
                        *options,
                    ],
                    input=data,
                    capture_output=True,
                    timeout=15,
                )

            raw = json.dumps(self.event.to_dict()).encode() + b"\n"
            result = run(
                "enqueue",
                "--key",
                self.a / "north/sensor.key",
                data=raw + b'{"bad":true}\n',
            )
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertEqual(json.loads(result.stdout)["pending"], 1)
            self.assertEqual(self.rows(self.a), [])
            result = run("drain", "--grant", self.a / "sensor")
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout)["pending"], 0)
            self.assertNotIn(self.token.encode(), result.stdout + result.stderr)
            self.assertEqual(self.rows(self.a), [self.event])
            self.assertEqual(self.rows(self.b), [self.event])

    def test_exchange_and_forward_authority(self):
        from unittest.mock import patch
        from argparse import Namespace
        from resilience import _operator
        from ops import Session, now

        args = Namespace(
            cmd="exchange",
            root=self.a,
            grant=self.a / "reader",
            config=self.a / "mapping",
            credential=self.a / "token",
        )
        start = now() - 1000
        with patch(
            "resilience.exchange", return_value=("north", "reader", "viewer", 30)
        ), patch("resilience.now", return_value=start):
            _operator(args)
        reader = Session.load(self.a, args.grant)
        self.assertEqual(reader.expires, start + 30000)
        with self.assertRaises(ValueError):
            issue(self.a, "north", "old", "viewer", self.a / "old", 1, issued_ms=start)
        args.cmd = "forward"
        args.id = "a" * 32
        args.deliver = False
        with patch("resilience.forward") as hook:
            with self.assertRaises(ValueError):
                _operator(args)
            hook.assert_not_called()
        args.grant = self.a / "lead"
        issue(self.a, "north", "lead", "responder", args.grant, 30)
        row = {"id": args.id}
        with patch("ops.Incidents.list", return_value=[row]), patch(
            "resilience.forward", return_value={}
        ) as hook, patch("builtins.print"):
            _operator(args)
            hook.assert_called_once_with(args.config, "north", row, deliver=False)
