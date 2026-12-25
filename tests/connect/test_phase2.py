"""Exercise the actual client serialization with in-memory sockets only."""

import io
import json
import sys
from http.client import HTTPSConnection
from typing import Any, Dict, List
from unittest.mock import Mock, patch
from urllib.parse import parse_qs

import pytest

from maple import connect
from maple.connect.__main__ import main
from maple.connect.outbound import post

MAIL = "reader@example.org"
TEAM = "19:group@thread.v2"
ID = "12345678901234567"
_TOPIC = "private_test"
# name, recipient, authority, status, reply
CASES = [
    ("gmail", MAIL, "gmail.googleapis.com", 200, {"id": "123"}),
    ("outlook", MAIL, "graph.microsoft.com", 202, None),
    ("sendgrid", MAIL, "api.sendgrid.com", 202, None),
    (
        "postmark",
        MAIL,
        "api.postmarkapp.com",
        200,
        {"ErrorCode": 0, "MessageID": "message"},
    ),
    ("resend", MAIL, "api.resend.com", 200, {"id": "123"}),
    (
        "slack",
        "C0123456789",
        "slack.com",
        200,
        {"ok": True, "channel": "C0123456789", "ts": "123.123456"},
    ),
    ("teams", TEAM, "graph.microsoft.com", 201, {"chatId": TEAM, "id": "123"}),
    ("discord", ID, "discord.com", 200, {"channel_id": ID, "id": "23456789012345678"}),
    (
        "googlechat",
        "room",
        "chat.googleapis.com",
        200,
        {"name": "spaces/room/messages/abc"},
    ),
    ("webex", "room", "webexapis.com", 200, {"roomId": "room", "id": "msg"}),
    ("line", "U" + "b" * 32, "api.line.me", 200, {"sentMessages": [{"id": "1"}]}),
    ("pushover", "b" * 30, "api.pushover.net", 200, {"status": 1, "request": "req"}),
    (
        "pushbullet",
        "device",
        "api.pushbullet.com",
        200,
        {
            "type": "note",
            "target_device_iden": "device",
            "active": True,
            "iden": "receipt",
        },
    ),
    (
        "ntfy",
        _TOPIC,
        "ntfy.sh",
        200,
        {"event": "message", "topic": _TOPIC, "id": "123"},
    ),
    (
        "expo",
        "ExpoPushToken[demo]",
        "exp.host",
        200,
        {"data": {"status": "ok", "id": "123"}},
    ),
    (
        "telegram",
        "123",
        "api.telegram.org",
        200,
        {"ok": True, "result": {"chat": {"id": 123}, "message_id": 9}},
    ),
    (
        "whatsapp",
        "15550100123",
        "graph.facebook.com",
        200,
        {"messaging_product": "whatsapp", "messages": [{"id": "wamid.fixture"}]},
    ),
]


class Wire:
    def __init__(self, status: int, body: bytes):
        self.written = bytearray()
        self.reply = (
            f"HTTP/1.1 {status} Fixture\r\nContent-Type: application/json\r\n"
            f"Content-Length: {len(body)}\r\nConnection: close\r\n\r\n"
        ).encode() + body

    def sendall(self, data: bytes) -> None:
        self.written.extend(data)

    def makefile(self, mode: str) -> io.BytesIO:
        return io.BytesIO(self.reply)

    def close(self) -> None:
        pass


@pytest.mark.parametrize("name,recipient,host,status,reply", CASES)
def test_offline_wire(
    name: str, recipient: str, host: str, status: int, reply: Any
) -> None:
    factory = getattr(connect, name)
    fixed: List[str] = []
    if recipient == MAIL:
        fixed = ["sender@example.org", "Digest"]
    if name == "whatsapp":
        fixed = ["1234567", "v23.0"]
    op = factory(*fixed, [recipient])
    assert op.name == name + ".send" and op.approval and op.credential == name
    grant = ("demo", "writer", op.name)
    secret = "123:synthetic" if name == "telegram" else "synthetic"
    resolve = Mock(return_value=secret)
    decision = Mock(return_value=False)
    audit = Mock(return_value=None)
    gw = connect.Gateway([op], [grant], audit=audit, resolve=resolve, approve=decision)
    args = {"recipient": recipient, "text": "Test ☃ & +"}
    wire = Wire(status, json.dumps(reply).encode() if reply else b"")
    hosts = []

    def attach(client: HTTPSConnection) -> None:
        hosts.append(client.host)
        setattr(client, "sock", wire)

    with patch.object(HTTPSConnection, "connect", attach):
        assert not gw.search("other", "writer")
        with pytest.raises(connect.ConnectError, match="denied"):
            gw.call("other", "writer", op.name, args)
        registry = gw.registry("demo", "writer")
        assert registry.execute(op.name, args).is_err()
        resolve.assert_not_called()
        decision.return_value = True
        with pytest.raises(connect.ConnectError):
            gw.call(*grant, {**args, "recipient": "forbidden"})
        assert not hosts
        receipt = registry.execute(op.name, args).unwrap()
        assert receipt["status"] == "accepted"
        assert set(receipt) <= {"status", "message_id"}
        assert hosts == [host]
        decision.assert_called_with(*grant, args)
        resolve.assert_called_with("demo", name)
    headers, body = bytes(wire.written).split(b"\r\n\r\n", 1)
    assert headers.startswith(b"POST /")
    assert b"Host: " + host.encode() + b"\r\n" in headers
    assert b"Content-Length: " + str(len(body)).encode() in headers
    if name == "pushover":
        assert parse_qs(body.decode())["message"] == [args["text"]]
    else:
        assert isinstance(json.loads(body), dict)
    for private in [args["text"], secret]:
        assert private not in repr(audit.call_args_list)
        assert private not in repr(receipt)


@pytest.mark.parametrize(
    "status,body",
    [
        (302, b"{}"),
        (429, b"{}"),
        (200, b'{"id":1,"id":2}'),
        (200, b'{"error":null}'),
        (200, b"{" + b" " * 65535 + b"}"),
        (200, b"[]"),
        (200, b"oops"),
    ],
)
def test_transport_refuses_ambiguous_reply(status: int, body: bytes) -> None:
    wire = Wire(status, body)
    with patch.object(
        HTTPSConnection, "connect", lambda client: setattr(client, "sock", wire)
    ):
        with pytest.raises(connect.ConnectError, match="failed") as error:
            post("fixture.invalid", "/send", {}, {})
    assert error.value.__context__ is None
    assert wire.written.count(b"POST /send ") == 1


def test_offline_inventory(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def inventory(query: str) -> List[Dict[str, Any]]:
        monkeypatch.setattr(sys, "argv", ["connect", "messaging", query])
        assert main() == 0
        rows: List[Dict[str, Any]] = json.loads(capsys.readouterr().out)
        return rows

    with patch.object(HTTPSConnection, "connect") as network:
        rows = inventory("")
        assert len(rows) == 17 and all(row["approval"] for row in rows)
        assert {row["operation"] for row in rows} == {
            case[0] + ".send" for case in CASES
        }
        assert len(inventory("EMAIL")) == 5
        assert inventory("WhatsApp")[0]["operation"] == "whatsapp.send"
        assert inventory("unconfigured") == []
        network.assert_not_called()
