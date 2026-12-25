"""Identity exchange uses only an in-process provider double."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from ops_identity import exchange


class IdentityTests(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.config = Path(folder.name) / "mapping"
        self.token = Path(folder.name) / "credential"
        for file in (self.config, self.token):
            file.touch(mode=0o600)
        self.token.write_bytes(b"opaque+/=&\n")
        self.mapping = dict(
            endpoint="https://id.example:8443/check",
            bearer="provider-test",
            issuer="https://id.example",
            audience="ops",
            subject="user-A",
            tenant="north",
            principal="lead",
            role="viewer",
        )
        self.config.write_text(json.dumps(self.mapping))
        transport = patch("ops_identity.HTTPSConnection")
        self.factory = transport.start()
        self.addCleanup(transport.stop)
        clock = patch("ops_identity.time.time_ns", return_value=100_500_000_000)
        clock.start()
        self.addCleanup(clock.stop)
        self.connection = self.factory.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.length = 0
        self.response.getheader.return_value = "application/json; charset=utf-8"
        self.claims = dict(
            active=True,
            iss=self.mapping["issuer"],
            aud="ops",
            sub="user-A",
            exp=120,
            tenant="south",
            role="responder",
        )
        self.response.read.return_value = json.dumps(self.claims).encode()

    def test_deny_unverified_claims(self) -> None:
        for change in (
            dict(active=False),
            dict(active=1),
            dict(iss="other"),
            dict(aud=["ops", "other"]),
            dict(aud="OPS"),
            dict(sub="user-a"),
            dict(exp=100),
            dict(exp=101),
            dict(exp=True),
            dict(exp="120"),
            dict(nbf=101),
            dict(iat=101),
            dict(iat=None),
            dict(error="denied"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.response.read.return_value = json.dumps(
                    self.claims | change
                ).encode()
                exchange(self.config, self.token)

    def test_invalid_mapping_never_sends(self) -> None:
        for change in (
            dict(role="producer"),
            dict(tenant="../bad"),
            dict(principal=["bad"]),
            dict(subject=""),
            dict(extra="x"),
            dict(bearer="test\nheader"),
            dict(endpoint="http://id.example/check"),
            dict(endpoint="https://id.example@other/check"),
            dict(endpoint="https://id.example/check#extra"),
            dict(endpoint="https://id.example/check?secret"),
        ):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.config.write_text(json.dumps(self.mapping | change))
                exchange(self.config, self.token)
        self.factory.assert_not_called()

    def test_require_private_bounded_files(self) -> None:
        for path in (self.config, self.token):
            path.chmod(0o644)
            with self.assertRaises(ValueError):
                exchange(self.config, self.token)
            path.chmod(0o600)
        for token in (b"", b"a\nb", b"x" * 8193):
            self.token.write_bytes(token)
            with self.assertRaises(ValueError):
                exchange(self.config, self.token)
        self.factory.assert_not_called()

    def test_invalid_response(self) -> None:
        valid = self.response.read.return_value
        for raw in (
            valid + b" " * 16384,
            b"[]",
            b"{}",
            b'{"active":false,' + valid[1:],
        ):
            self.response.read.return_value = raw
            with self.assertRaises(ValueError):
                exchange(self.config, self.token)
        self.response.read.return_value = valid
        self.response.getheader.return_value = "text/html"
        with self.assertRaises(ValueError):
            exchange(self.config, self.token)

    def test_redirect_and_timeout_no_retry_or_disclosure(self) -> None:
        self.response.status = 307
        with self.assertRaises(ValueError):
            exchange(self.config, self.token)
        self.connection.request.assert_called_once()
        self.connection.getresponse.side_effect = TimeoutError("opaque provider-test")
        with self.assertRaises(ValueError) as error:
            exchange(self.config, self.token)
        self.assertNotIn("opaque", str(error.exception))
        self.assertNotIn("provider-test", str(error.exception))
        self.assertEqual(self.connection.close.call_count, 2)
        self.assertEqual(self.connection.request.call_count, 2)

    def test_exact_mapping_and_capped_remaining_ttl(self) -> None:
        self.assertEqual(
            exchange(self.config, self.token), ("north", "lead", "viewer", 19)
        )
        self.factory.assert_called_once_with("id.example", 8443, timeout=5)
        self.connection.request.assert_called_once_with(
            "POST",
            "/check",
            b"token=opaque%2B%2F%3D%26",
            {
                "Content-Type": "application/x-www-form-urlencoded",
                "Authorization": "Bearer provider-test",
                "Accept": "application/json",
            },
        )
        self.config.write_text(json.dumps(self.mapping | dict(role="responder")))
        self.response.read.return_value = json.dumps(
            self.claims | dict(exp=999)
        ).encode()
        self.assertEqual(
            exchange(self.config, self.token), ("north", "lead", "responder", 300)
        )
