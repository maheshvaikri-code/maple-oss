# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline notification request and receipt contracts."""

from typing import Any, Callable, Dict
from unittest.mock import patch

import pytest

from maple.connect import notify
from maple.connect.contract import ConnectError, Operation

Factory = Callable[..., Operation]
USER = "U" + "a" * 32
KEY = "a" * 30
DEVICE = "Device123"
TOPIC = "topic_1"
PUSH = "ExponentPushToken[example-1]"
TEXT = "Ready ✓"
BEARER = {"Authorization": "Bearer example"}


@pytest.mark.parametrize(
    "factory,target",
    [
        (notify.line, "C" + "a" * 32),
        (notify.pushover, KEY + "," + KEY),
        (notify.pushbullet, ""),
        (notify.ntfy, "one,two"),
        (notify.ntfy, "x" * 65),
        (notify.expo, PUSH + "," + PUSH),
    ],
)
def test_invalid_target(factory: Factory, target: str) -> None:
    with pytest.raises(ConnectError, match="^invalid$"):
        factory([target])


@pytest.mark.parametrize(
    "factory,target,reply",
    [
        (notify.line, USER, {"sentMessages": []}),
        (notify.line, USER, {"sentMessages": [{"id": "1"}, {"id": "2"}]}),
        (notify.line, USER, {"sentMessages": [{"id": None}]}),
        (notify.pushover, KEY, {"status": True, "request": "1"}),
        (notify.pushover, KEY, {"status": 0, "request": "1"}),
        (
            notify.pushbullet,
            DEVICE,
            {
                "iden": "1",
                "active": True,
                "type": "note",
                "target_device_iden": "wrong",
            },
        ),
        (notify.ntfy, TOPIC, {"id": "1", "topic": "wrong", "event": "message"}),
        (notify.expo, PUSH, {"data": {"status": "error", "id": "1"}}),
        (
            notify.expo,
            PUSH,
            {"data": {"status": "ok", "id": "1"}, "errors": ["private"]},
        ),
        (notify.expo, PUSH, {"data": [{"status": "ok", "id": "1"}]}),
    ],
)
def test_rejected_or_malformed_reply(
    factory: Factory, target: str, reply: Dict[str, Any]
) -> None:
    with patch.object(notify, "post", return_value=reply) as send:
        with pytest.raises(ConnectError, match="^failed$"):
            factory([target]).handler({"recipient": target, "text": TEXT}, "example")
        send.assert_called_once()


@pytest.mark.parametrize(
    "factory,target,host,path,payload,headers,reply,options",
    [
        (
            notify.line,
            USER,
            "api.line.me",
            "/v2/bot/message/push",
            {"to": USER, "messages": [{"type": "text", "text": TEXT}]},
            BEARER,
            {"sentMessages": [{"id": "123", "quoteToken": "private"}]},
            {},
        ),
        (
            notify.pushover,
            KEY,
            "api.pushover.net",
            "/1/messages.json",
            {"user": KEY, "token": "example", "message": TEXT},
            {},
            {"status": 1, "request": "123"},
            {"form": True},
        ),
        (
            notify.pushbullet,
            DEVICE,
            "api.pushbullet.com",
            "/v2/pushes",
            {"device_iden": DEVICE, "type": "note", "body": TEXT},
            {"Access-Token": "example"},
            {
                "iden": "123",
                "type": "note",
                "active": True,
                "target_device_iden": DEVICE,
            },
            {},
        ),
        (
            notify.ntfy,
            TOPIC,
            "ntfy.sh",
            "/",
            {"topic": TOPIC, "message": TEXT},
            BEARER,
            {"id": "123", "event": "message", "topic": TOPIC},
            {},
        ),
        (
            notify.expo,
            PUSH,
            "exp.host",
            "/--/api/v2/push/send",
            {"to": PUSH, "body": TEXT},
            BEARER,
            {"data": {"status": "ok", "id": "123"}},
            {},
        ),
    ],
)
def test_single_approved_target(
    factory: Factory,
    target: str,
    host: str,
    path: str,
    payload: dict,
    headers: dict,
    reply: dict,
    options: dict,
) -> None:
    op = factory([target], credential="alias")
    assert op.name == factory.__name__ + ".send"
    assert op.credential == "alias" and op.approval
    assert op.fields == ("recipient", "text")
    with patch.object(
        notify, "post", return_value={**reply, "future": "private"}
    ) as send:
        with pytest.raises(ConnectError, match="^invalid$"):
            op.handler({"recipient": "other", "text": TEXT}, "example")
        send.assert_not_called()
        receipt = op.handler({"recipient": target, "text": TEXT}, "example")
        send.assert_called_once_with(host, path, payload, headers, **options)
        assert receipt == {"status": "accepted", "message_id": "123"}
