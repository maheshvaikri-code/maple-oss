"""Synthetic SnapLLM contract fixtures. Never contact a live model."""

import json
import unittest
from typing import Mapping, cast
from unittest.mock import patch

from maple.observe import RateCard
from ops_qwen import complete

_COUNTS = dict(
    prompt_tokens=36,
    completion_tokens=5,
    total_tokens=41,
    tokens_per_second=24.9,
    context_tokens=35,
)
_CHOICE = dict(
    message=dict(role="assistant", content="private answer"), finish_reason="stop"
)
_REPLY = dict(model="qwen3-8b", choices=[_CHOICE], usage=_COUNTS, cache_hit=True)
_ARGS = ("private prompt", "org", "probe")
_RATES = RateCard("v1", 2, 4, 1, 6)


class QwenTests(unittest.TestCase):
    def setUp(self) -> None:
        patched = patch("ops_qwen.HTTPConnection")
        self.addCleanup(patched.stop)
        self.http = patched.start()
        self.connection = self.http.return_value
        self.response = self.connection.getresponse.return_value
        self.response.status = 200
        self.response.length = 0
        self.reply(_REPLY)

    def reply(self, data: object) -> None:
        self.response.read.return_value = json.dumps(data).encode()

    def test_invalid_input_before_request(self) -> None:
        for prompt in ("", "  ", "\ud800", "a" * 16385, "界" * 6000, None):
            with self.assertRaises(ValueError):
                complete(cast(str, prompt), "org", "probe")
        with self.assertRaises(ValueError):
            complete("test", "bad tenant", "probe")
        with self.assertRaises(ValueError):
            complete(*_ARGS, rates=cast(RateCard, {}))
        self.http.assert_not_called()

    def test_transport_errors_are_private_and_never_retried(self) -> None:
        for status in (307, 500):
            self.response.status = status
            with self.assertRaises(ValueError):
                complete(*_ARGS)
        self.response.read.assert_not_called()
        self.connection.getresponse.side_effect = TimeoutError("private")
        with self.assertRaises(ValueError) as exc:
            complete(*_ARGS)
        self.assertNotIn("private", str(exc.exception))
        self.assertEqual(self.connection.request.call_count, 3)
        self.assertEqual(self.connection.close.call_count, 3)

    def test_truncated_http_response(self) -> None:
        self.response.length = 10
        with self.assertRaises(ValueError):
            complete(*_ARGS)

    def test_slow_response_exceeds_total_deadline(self) -> None:
        with patch("ops_qwen.time.monotonic", side_effect=[1, 2, 32]):
            with self.assertRaises(ValueError):
                complete(*_ARGS)

    def test_invalid_responses(self) -> None:
        for body in (
            b'{"private":',
            b"\xff",
            b"[" * 5000,
            b" " * (256 * 1024) + json.dumps(_REPLY).encode(),
            b'{"model":"other",' + json.dumps(_REPLY).encode()[1:],
        ):
            self.response.read.return_value = body
            with self.assertRaises(ValueError) as exc:
                complete(*_ARGS)
            self.assertNotIn("private", str(exc.exception))
        changes: Mapping[str, object]
        for changes in (
            dict(model="other"),
            dict(choices=[]),
            dict(choices=[_CHOICE] * 2),
            dict(choices=[dict(_CHOICE, finish_reason="length")]),
            dict(
                choices=[dict(_CHOICE, message={"role": "user", "content": "secret"})]
            ),
            dict(
                choices=[dict(_CHOICE, message={"role": "assistant", "content": None})]
            ),
            dict(unknown=float("nan")),
            dict(error="private"),
            dict(usage=[]),
        ):
            self.reply(dict(_REPLY, **changes))
            with self.assertRaises(ValueError):
                complete(*_ARGS)

    def test_inconsistent_counts(self) -> None:
        for counts in (
            {"prompt_tokens": 4},
            dict(_COUNTS, completion_tokens=True),
            dict(_COUNTS, total_tokens=42),
            dict(_COUNTS, cached_tokens=-1),
            dict(_COUNTS, prompt_tokens_details=[]),
            dict(_COUNTS, completion_tokens_details={"reasoning_tokens": 6}),
            dict(_COUNTS, cached_tokens=2, prompt_tokens_details={"cached_tokens": 1}),
        ):
            self.reply(dict(_REPLY, usage=counts))
            with self.assertRaises(ValueError):
                complete(*_ARGS)

    def test_loopback_content_separation_and_observed_usage(self) -> None:
        answer, event = complete(*_ARGS, rates=_RATES)
        self.http.assert_called_once_with("127.0.0.1", 6930, timeout=30)
        method, path, body, headers = self.connection.request.call_args.args
        self.assertEqual((method, path), ("POST", "/v1/chat/completions"))
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertEqual(
            json.loads(body),
            dict(
                model="qwen3-8b",
                stream=False,
                messages=[dict(role="user", content=_ARGS[0])],
            ),
        )
        self.response.read.assert_called_once_with(256 * 1024 + 1)
        self.assertEqual(answer, "private answer")
        self.assertNotIn("private", str(event))
        self.assertEqual(
            (event.tenant, event.producer, event.kind, event.model),
            ("org", "probe", "model", "qwen3-8b"),
        )
        self.assertEqual(
            (event.prompt_tokens, event.completion_tokens, event.cached_tokens),
            (36, 5, 0),
        )
        self.assertIsNone(event.cost_nusd)
        _, second = complete(*_ARGS, rates=RateCard("flat", 2, 4, 2, 4))
        self.assertEqual(second.cost_nusd, 92)
        self.assertNotEqual(event.event_id, second.event_id)
        self.assertNotEqual(event.trace_id, second.trace_id)

    def test_absent_usage(self) -> None:
        data = dict(_REPLY)
        del data["usage"]
        self.reply(data)
        _, event = complete(*_ARGS, rates=_RATES)
        self.assertIsNone(event.prompt_tokens)
        self.assertIsNone(event.completion_tokens)
        self.assertIsNone(event.cost_nusd)

    def test_price_only_explicit_details(self) -> None:
        for details in (
            dict(
                prompt_tokens_details={"cached_tokens": 8},
                completion_tokens_details={"reasoning_tokens": 2},
            ),
            dict(cached_tokens=8, reasoning_tokens=2),
        ):
            self.reply(dict(_REPLY, usage=dict(_COUNTS, **details)))
            _, event = complete(*_ARGS, rates=_RATES)
            self.assertEqual(
                (event.cached_tokens, event.reasoning_tokens, event.cost_nusd),
                (8, 2, 88),
            )
