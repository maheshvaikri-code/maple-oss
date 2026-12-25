import hashlib
import hmac
import json
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ops_hook import forward


class HookTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "hook.json"
        self.path.touch(mode=0o600)
        self.config = dict(
            tenant="org", url="https://hooks.example/notify", key=secrets.token_hex(32)
        )
        self.path.write_text(json.dumps(self.config))
        self.row = dict(id="a" * 32, state="open", queue="reliability", code="errors")
        transport = patch("ops_hook.HTTPSConnection")
        self.https = transport.start()
        self.addCleanup(transport.stop)
        self.conn = self.https.return_value
        self.conn.getresponse.return_value.status = 204

    def test_preview_and_wire_allowlist(self) -> None:
        row = dict(self.row, name="internal", acknowledged_by="alice", extra="private")
        preview = forward(self.path, "org", row)
        self.https.assert_not_called()
        payload = dict(self.row, tenant="org")
        digest = hashlib.sha256(f"org:{row['id']}:open".encode()).hexdigest()
        self.assertEqual(
            preview, dict(delivered=False, incident=payload, idempotency_key=digest)
        )
        receipt = forward(self.path, "org", row, deliver=True)
        self.assertEqual(receipt, dict(preview, delivered=True))
        self.assertEqual(self.https.call_args.args, ("hooks.example",))
        self.assertEqual(self.https.call_args.kwargs["timeout"], 5)
        body = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        mac = hmac.digest(bytes.fromhex(self.config["key"]), body, "sha256").hex()
        self.conn.request.assert_called_once_with(
            "POST",
            "/notify",
            body,
            {
                "Content-Type": "application/json",
                "Idempotency-Key": digest,
                "X-Maple-Signature": "sha256=" + mac,
            },
        )
        self.conn.close.assert_called_once()

    def test_invalid_config_never_sends(self) -> None:
        for url in (
            "http://hooks.example/path",
            "https://user@hooks.example/path",
            "https://hooks.example/?key=123",
            "https://hooks.example/#part",
            "https://hooks.example/\nother",
            "https://hooks.example//other",
            "https://hooks.example/../other",
            "https://",
            "https://hooks.example:80/x",
        ):
            self.path.write_text(json.dumps(dict(self.config, url=url)))
            with self.assertRaises(ValueError):
                forward(self.path, "org", self.row, deliver=True)
        for invalid in (
            json.dumps(dict(self.config, tenant="other")),
            json.dumps(dict(self.config, key="ab")),
            json.dumps(dict(self.config, extra="private")),
            '{"tenant":"org",' + json.dumps(self.config)[1:],
            " " * 4096 + json.dumps(self.config),
            "[]",
        ):
            self.path.write_text(invalid)
            with self.assertRaises(ValueError):
                forward(self.path, "org", self.row, deliver=True)
        self.path.write_text(json.dumps(self.config))
        self.path.chmod(0o644)
        with self.assertRaises(ValueError):
            forward(self.path, "org", self.row, deliver=True)
        self.https.assert_not_called()

    def test_invalid_incident_or_implicit_delivery_never_sends(self) -> None:
        for change in (
            {"tenant": "other"},
            {"code": "private"},
            {"queue": "billing"},
            {"id": "bad"},
            {"state": "pending"},
            {"id": None},
            {"code": ["errors"]},
        ):
            with self.assertRaises(ValueError):
                forward(self.path, "org", self.row | change, deliver=True)
        with self.assertRaises(ValueError):
            forward(self.path, "org", {}, deliver=True)
        with self.assertRaises(ValueError):
            forward(self.path, "org", self.row, deliver=json.loads("1"))
        self.https.assert_not_called()

    def test_retry_after_timeout_and_state_changes(self) -> None:
        self.conn.getresponse.side_effect = TimeoutError(self.config["key"])
        with self.assertRaises(ValueError) as caught:
            forward(self.path, "org", self.row, deliver=True)
        self.assertNotIn(self.config["key"], str(caught.exception))
        first = self.conn.request.call_args
        self.conn.getresponse.side_effect = None
        receipt = forward(self.path, "org", self.row, deliver=True)
        self.assertEqual(first, self.conn.request.call_args)
        keys = {receipt["idempotency_key"]}
        for state in ("acknowledged", "resolved"):
            row = dict(self.row, state=state)
            keys.add(forward(self.path, "org", row)["idempotency_key"])
        self.assertEqual(len(keys), 3)

    def test_refusal_and_redirect_do_not_retry(self) -> None:
        for count, status in enumerate((307, 400, 429, 503), 1):
            self.conn.getresponse.return_value.status = status
            with self.assertRaises(ValueError):
                forward(self.path, "org", self.row, deliver=True)
            self.assertEqual(self.conn.request.call_count, count)
            self.assertEqual(self.conn.close.call_count, count)
