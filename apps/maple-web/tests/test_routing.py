import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest.mock import patch

from maple_bot.engine import Bot
from pilot import pairing
from routing import Router


class RoutingTests(unittest.TestCase):
    def setUp(self) -> None:
        self.dispatch = Router(Bot.load([]))
        self.query = dict(question="returns policy", route="bot")

    def test_bot_and_unknown(self) -> None:
        self.assertIn("30 days", self.dispatch("ask", self.query)["answer"])
        self.assertIn(
            "No match",
            self.dispatch("ask", dict(self.query, question="asteroid"))["answer"],
        )

    def test_disabled_and_invalid(self) -> None:
        with patch("routing.HTTPConnection") as connection:
            invalid: list[dict[str, Any]] = [
                {},
                dict(self.query, path="/"),
                dict(self.query, route="cloud"),
                *[
                    dict(self.query, question=q)
                    for q in [" ", "x" * 501, "abc\n", None, 1]
                ],
            ]
            for body in invalid:
                with self.assertRaises(ValueError):
                    self.dispatch("ask", body)
            for action in ("submit", "status", "ask"):
                with self.assertRaises(RuntimeError):
                    self.dispatch(action, dict(self.query, route="model"))
            connection.assert_not_called()

    def test_model(self) -> None:
        dispatch = Router(Bot.load([]), ollama=True)
        query = dict(self.query, route="model")
        with patch("routing.HTTPConnection") as connection:
            client = connection.return_value
            response = client.getresponse.return_value
            response.status = 200
            good = dict(
                done=True,
                model="qwen3:8b",
                message=dict(role="assistant", content="Local"),
            )
            response.read.return_value = json.dumps(good).encode()
            self.assertEqual(dispatch("ask", query), {"answer": "Local"})
            self.assertEqual(client.request.call_args.args[:2], ("POST", "/api/chat"))
            for bad in [
                b"x" * 65537,
                b"{}",
                *[
                    json.dumps(v).encode()
                    for v in [
                        dict(good, model="remote"),
                        dict(good, done=False),
                        dict(
                            good,
                            message=dict(
                                role="assistant", tool_calls=[{}], content="act"
                            ),
                        ),
                    ]
                ],
            ]:
                response.read.return_value = bad
                with self.assertRaises(RuntimeError):
                    dispatch("ask", query)
            response.status = 302
            with self.assertRaises(RuntimeError):
                dispatch("ask", query)

    def test_private_pairing(self) -> None:
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "pair"
            with pairing(path, "x"):
                self.assertEqual(path.stat().st_mode & 0o777, 0o600)
                with self.assertRaises(FileExistsError), pairing(path, "bad"):
                    self.fail()
                self.assertEqual(path.read_text().strip(), "x")
            self.assertFalse(path.exists())
            path.parent.chmod(0o755)
            with self.assertRaises(PermissionError), pairing(path, "x"):
                self.fail()
