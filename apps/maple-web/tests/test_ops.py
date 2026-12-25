"""Two real loopback gateways sharing a private ledger and incident store."""

import json
import secrets
import tempfile
import time
import unittest
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread

from maple.observe import Event, Ledger, sign
from ops import issue, serve
from ops_sender import send


class OperationsTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.org = self.root / "north"
        self.org.mkdir(mode=0o700)
        self.key = secrets.token_bytes(32)
        path = self.org / "sensor.key"
        path.touch(mode=0o600)
        path.write_bytes(self.key)
        self.files = []
        self.tokens = {}
        for principal, role in (
            ("sensor", "producer"),
            ("reader", "viewer"),
            ("lead", "responder"),
        ):
            path = self.root / principal
            issue(self.root, "north", principal, role, path, 600)
            self.files.append(path)
            self.tokens[principal] = json.loads(path.read_bytes())["token"]
        self.ports = []
        self.servers = []
        for _ in range(2):
            server = serve(self.root, self.files, 0)
            thread = Thread(target=server.serve_forever, args=(0.01,))
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            self.ports.append(server.server_port)
            self.servers.append(server)
        event = Event(
            "north",
            "sensor",
            "evt",
            "trace",
            time.time_ns() // 1000000 - 1000,
            "agent",
            "error",
            "cost",
        )
        self.batch = sign([event], self.key)

    def post(self, who, route, body):
        port = self.ports[-1]
        conn = HTTPConnection("127.0.0.1", port, timeout=4)
        try:
            conn.request(
                "POST",
                "/api/" + route,
                json.dumps(body),
                {
                    "Origin": "http://127.0.0.1:" + str(port),
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + self.tokens[who],
                },
            )
            r = conn.getresponse()
            return r.status, json.loads(r.read())
        finally:
            conn.close()

    def test_failover_scope_and_transition(self):
        self.assertEqual(
            send(self.batch, self.tokens["sensor"], self.ports)["added"], 1
        )
        self.servers[0].shutdown()
        self.servers[0].server_close()
        self.assertEqual(
            send(self.batch, self.tokens["sensor"], self.ports)["added"], 0
        )
        self.assertEqual(len(Ledger(self.org / "events.db", "north").read()), 1)
        self.assertEqual(self.post("sensor", "score", {"hours": 24})[0], 403)
        self.assertEqual(
            self.post("reader", "score", {"hours": 24})[1]["tenant"], "north"
        )
        self.assertEqual(
            self.post("reader", "score", {"hours": 24, "tenant": "other"})[0], 400
        )
        self.assertEqual(self.post("reader", "stream", {})[0], 403)
        self.assertEqual(self.post("lead", "scan", {})[1]["opened"], 0)
        items = self.post("lead", "incidents", {})[1]["items"]
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["queue"], "reliability")
        command = dict(id=items[0]["id"], action="acknowledge")
        self.assertEqual(self.post("reader", "transition", command)[0], 403)
        self.assertEqual(self.post("lead", "transition", command)[0], 200)
        command["action"] = "resolve"
        self.assertEqual(self.post("lead", "transition", command)[0], 200)
        record = self.post("lead", "incidents", {})[1]["items"][0]
        self.assertEqual(record["acknowledged_by"], "lead")
        self.assertEqual(record["resolved_by"], "lead")

        self.assertEqual(
            send(self.batch, self.tokens["sensor"], self.ports)["added"], 0
        )
        self.assertEqual(self.post("lead", "scan", {})[1]["opened"], 0)
        self.assertEqual(self.post("lead", "incidents", {})[1]["items"], [record])
        event = Event(
            "north",
            "sensor",
            "new",
            "trace",
            time.time_ns() // 1000000,
            "agent",
            "error",
            "cost",
        )
        send(sign([event], self.key), self.tokens["sensor"], self.ports)
        self.assertEqual(len(self.post("lead", "incidents", {})[1]["items"]), 2)

    def test_shared_and_rotated_secrets(self):
        other = self.root / "south"
        other.mkdir(mode=0o700)
        key = other / "another.key"
        key.touch(mode=0o600)
        key.write_bytes(self.key)
        grant = self.root / "extra"
        issue(self.root, "south", "another", "producer", grant, 600)
        with self.assertRaises(ValueError):
            unexpected = serve(self.root, self.files + [grant], 0)
            unexpected.server_close()
        newkey = secrets.token_bytes(32)
        (self.org / "sensor.key").write_bytes(newkey)
        event = Event("north", "sensor", "changed", "trace", 123, "agent", "ok", "cost")
        with self.assertRaises(ValueError):
            send(sign([event], newkey), self.tokens["sensor"], self.ports)

    def test_revocation_and_origin(self):
        for tenant, producer in [("other", "sensor"), ("north", "another")]:
            event = Event(tenant, producer, "e", "t", 123, "agent", "ok", "demo")
            with self.assertRaises(ValueError):
                send(sign([event], self.key), self.tokens["sensor"], self.ports)
        self.assertEqual(Ledger(self.org / "events.db", "north").read(), [])
        self.files[1].rename(self.root / "revoked")
        for p in self.ports.copy():
            self.ports.reverse()
            self.assertEqual(self.post("reader", "score", {"hours": 24})[0], 401)
        self.assertEqual(self.post("lead", "incidents", {})[0], 200)
