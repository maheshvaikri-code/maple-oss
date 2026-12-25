"""Private loopback sender and streaming failure boundaries."""

import base64
import hashlib
import io
import json
import unittest
from typing import cast
from unittest.mock import Mock, call, patch

from maple.observe import Event, sign
from ops_sender import send, stream

_TOKEN = "1a" * 32
_KEY = bytes(range(32))
_EVENT = Event("org", "svc", "e", "trace", 0, "agent", "ok", "bot")
_LINE = json.dumps(_EVENT.to_dict()).encode() + b"\n"
_BATCH = sign([_EVENT], _KEY)
_RECEIPT = hashlib.sha256(_BATCH).hexdigest()
_ACK = {"added": 0, "receipt": _RECEIPT}


def _connection(status: int = 200, raw: bytes = json.dumps(_ACK).encode()) -> Mock:
    conn = Mock()
    response = conn.getresponse.return_value
    response.status = status
    response.read.return_value = raw
    response.length = 0
    return conn


@patch("ops_sender.HTTPConnection")
class SenderTest(unittest.TestCase):
    def test_invalid_configuration_never_connects(self, connect: Mock) -> None:
        for ports in ([], [0], [True], [1, 65536], [3, 3], [1, 2, 3], ["localhost"]):
            with self.assertRaises(ValueError):
                send(_BATCH, _TOKEN, cast(list[int], ports))
        for token in ("", _TOKEN.upper(), _TOKEN + "\n", "g" * 64):
            with self.assertRaises(ValueError):
                send(_BATCH, token, [1])
        for batch in (b"", "bad", bytes(11001)):
            with self.assertRaises(ValueError):
                send(cast(bytes, batch), _TOKEN, [1])
        connect.assert_not_called()

    def test_no_failover_on_refusal_or_redirect(self, connect: Mock) -> None:
        for status in (301, 307, 400, 401, 403, 409, 413, 422):
            conn = _connection(status)
            connect.side_effect = [conn]
            with self.assertRaises(ValueError):
                send(_BATCH, _TOKEN, [80, 81])
            conn.getresponse.return_value.read.assert_not_called()
            conn.close.assert_called_once()

    def test_failover_replays_identical_request(self, connect: Mock) -> None:
        for status in (429, 500, 503):
            connect.reset_mock()
            pair = [_connection(status), _connection()]
            connect.side_effect = pair
            self.assertEqual(send(_BATCH, _TOKEN, [80, 81]), _ACK)
            self.assertEqual(connect.call_count, 2)
            for index, conn in enumerate(pair):
                port = 80 + index
                args, kwargs = connect.call_args_list[index]
                self.assertEqual(args, ("127.0.0.1", port))
                self.assertTrue(0 < kwargs["timeout"] <= 10)
                conn.request.assert_called_once_with(
                    "POST",
                    "/api/stream",
                    json.dumps({"batch": base64.b64encode(_BATCH).decode()}).encode(),
                    {
                        "Content-Type": "application/json",
                        "Origin": f"http://127.0.0.1:{port}",
                        "Authorization": f"Bearer {_TOKEN}",
                    },
                )
                conn.close.assert_called_once()

    def test_malformed_success_needs_valid_backup_ack(self, connect: Mock) -> None:
        duplicate = b'{"added":1,' + json.dumps(_ACK).encode()[1:]
        for raw in [b"?", b"[]", duplicate, b" " * 4096 + json.dumps(_ACK).encode()] + [
            json.dumps(dict(_ACK, **change)).encode()
            for change in (
                {"added": True},
                {"added": -1},
                {"receipt": _RECEIPT.upper()},
                {"extra": 0},
            )
        ]:
            connect.reset_mock()
            connect.side_effect = [_connection(raw=raw), _connection()]
            self.assertEqual(send(_BATCH, _TOKEN, [1, 2]), _ACK)
            self.assertEqual(connect.call_count, 2)

    def test_disconnected_and_timeout_stop_without_data_leak(
        self, connect: Mock
    ) -> None:
        first, second = _connection(), _connection()
        first.request.side_effect = ConnectionRefusedError(_TOKEN)
        second.getresponse.side_effect = TimeoutError(_TOKEN)
        connect.side_effect = [first, second]
        with self.assertRaises(ValueError) as failure:
            send(_BATCH, _TOKEN, [1, 2])
        self.assertNotIn(_TOKEN, str(failure.exception))
        second.getresponse.assert_called_once()

    def test_stream_ack_before_next_line_then_stop(self, connect: Mock) -> None:
        source = io.BytesIO(_LINE * 3)
        positions: list[tuple[int, dict]] = []
        connect.side_effect = [_connection(), _connection(403)]
        with self.assertRaises(ValueError):
            stream(
                source,
                _TOKEN,
                [1],
                _KEY,
                lambda ack: positions.append((source.tell(), ack)),
            )
        self.assertEqual(positions, [(len(_LINE), _ACK)])
        self.assertEqual(source.tell(), len(_LINE) * 2)

    def test_bad_line_never_sends(self, connect: Mock) -> None:
        for line in (
            b'{"version":1,' + _LINE[1:],
            b'{"secret":123}\n',
            b" " * 20000 + _LINE,
            b"\xff\n",
            b"\n",
        ):
            source = io.BytesIO(line + _LINE)
            with self.assertRaises(ValueError):
                stream(source, _TOKEN, [1], _KEY, self.fail)
            self.assertLessEqual(source.tell(), min(16385, len(line)))
        connect.assert_not_called()

    def test_stream_replay_and_eof(self, connect: Mock) -> None:
        connect.side_effect = [_connection(), _connection()]
        callback = Mock()
        stream(io.BytesIO(_LINE + _LINE.rstrip()), _TOKEN, [1], _KEY, callback)
        self.assertEqual(callback.call_args_list, [call(_ACK), call(_ACK)])

    def test_truncated_ack_ambiguous(self, connect: Mock) -> None:
        conn = _connection()
        conn.getresponse.return_value.length = 1
        connect.side_effect = [conn]
        with self.assertRaises(ValueError):
            send(_BATCH, _TOKEN, [1])
        conn.getresponse.return_value.close.assert_called_once()

    def test_callback_failure_stops_stream(self, connect: Mock) -> None:
        source = io.BytesIO(_LINE * 2)
        connect.side_effect = [_connection()]
        with self.assertRaises(BrokenPipeError):
            stream(source, _TOKEN, [1], _KEY, Mock(side_effect=BrokenPipeError))
        self.assertEqual(source.tell(), len(_LINE))
