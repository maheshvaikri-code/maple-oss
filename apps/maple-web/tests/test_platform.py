"""Session isolation at the actual HTTP boundary."""

import json
import unittest
from http.client import HTTPConnection
from threading import Thread
from unittest.mock import patch

from gateway import platform_server
from web_sessions import Sessions

from maple.durable import Database, DurableClient


class PlatformTests(unittest.TestCase):
    def setUp(self) -> None:
        grant = patch.object(Database, "call", return_value=True)
        self.allowed = grant.start()
        self.addCleanup(grant.stop)
        self.sessions = Sessions("lab")
        self.client = DurableClient(Database("alice", "postgres"), "alpha")
        self.token = self.sessions.issue(self.client, "submitter")
        self.server = platform_server(self.sessions, port=0)
        thread = Thread(target=self.server.serve_forever, args=(0.01,))
        thread.start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def post(self, token: str, path: str, **body: object) -> tuple[int, dict[str, str]]:
        port = self.server.server_port
        conn = HTTPConnection("127.0.0.1", port, timeout=3)
        try:
            conn.request(
                "POST",
                "/api/" + path,
                json.dumps(body),
                {
                    "Authorization": "Bearer " + token,
                    "Origin": f"http://127.0.0.1:{port}",
                    "Content-Type": "application/json",
                },
            )
            res = conn.getresponse()
            data = res.read()
            self.assertFalse(token.encode() in data)
            return res.status, json.loads(data)
        finally:
            conn.close()

    def test_missing_grant(self) -> None:
        self.allowed.return_value = False
        with self.assertRaises(PermissionError):
            self.sessions.issue(self.client, "reader")
        self.assertEqual(self.post(self.token, "v1/session")[0], 403)

    def test_scope(self) -> None:
        code, identity = self.post(self.token, "v1/session")
        self.assertEqual(code, 200)
        scope = identity["scope"]
        self.assertEqual(
            identity,
            dict(scope=scope, tenant="alpha", principal="alice", role="submitter"),
        )
        reader = self.sessions.issue(self.client, "reader")
        self.assertEqual(self.post(reader, "v1/session")[1]["scope"], scope)
        self.assertEqual(self.post(reader, "v1/submit", scope=scope)[0], 403)
        for user, workspace in [("bob", "alpha"), ("alice", "beta")]:
            other = self.sessions.issue(
                DurableClient(Database(user, "postgres"), workspace), "submitter"
            )
            self.assertNotEqual(self.post(other, "v1/session")[1]["scope"], scope)
            for action in ("status", "submit"):
                self.assertEqual(self.post(other, "v1/" + action, scope=scope)[0], 403)
        self.assertEqual(self.post(self.token, "v1/session", role="reader")[0], 400)
        self.assertEqual(self.post(self.token, "v1/submit")[0], 403)
        self.assertEqual(self.post(self.token, "submit")[0], 404)
        self.assertEqual(
            self.post(self.token, "v1/status", scope=scope, principal="bob")[0], 400
        )

    def test_expiry_revocation_and_roles(self) -> None:
        with self.assertRaises(ValueError):
            self.sessions.issue(self.client, "owner")
        for ttl in (0, -1, True, 901):
            with self.assertRaises(ValueError):
                self.sessions.issue(self.client, "reader", ttl_seconds=ttl)
        self.sessions.revoke(self.token)
        self.assertEqual(self.post(self.token, "v1/session")[0], 401)
        with patch("web_sessions.monotonic", return_value=100):
            token = self.sessions.issue(self.client, "reader", ttl_seconds=3)
        with patch("web_sessions.monotonic", return_value=103):
            self.assertEqual(self.post(token, "v1/session")[0], 401)
