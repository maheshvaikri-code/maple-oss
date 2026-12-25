# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Synthetic request and receipt checks for workplace chat."""

from typing import Callable, Dict, Optional, Tuple
from unittest.mock import patch

import pytest

from maple import __version__
from maple.connect import ConnectError, Operation, chat

_CHANNEL = "C0123456789"
_CHAT = "19:group123@thread.v2"
_DISCORD = "123456789012345678"
_SPACE = "AAAAabc-12"
_ROOM = "Y2lzY29zcGFyazovL3VzL1JPT00vZmFrZQ"
_BEARER = {"Authorization": "Bearer fixture"}
_TEXT = "Hello & <world> @everyone"
_CASES = [
    (
        chat.slack,
        _CHANNEL,
        "slack.com",
        "/api/chat.postMessage",
        {
            "channel": _CHANNEL,
            "text": "Hello &amp; &lt;world&gt; @everyone",
            "mrkdwn": False,
            "parse": "none",
            "unfurl_links": False,
            "unfurl_media": False,
        },
        _BEARER,
        {},
        "channel",
        "ts",
        "1503435956.000247",
    ),
    (
        chat.teams,
        _CHAT,
        "graph.microsoft.com",
        f"/v1.0/chats/{_CHAT}/messages",
        {"body": {"contentType": "text", "content": _TEXT}},
        _BEARER,
        {"status": 201},
        "chatId",
        "id",
        "1616991463150",
    ),
    (
        chat.discord,
        _DISCORD,
        "discord.com",
        f"/api/v10/channels/{_DISCORD}/messages",
        {"content": _TEXT, "allowed_mentions": {"parse": []}},
        {
            "Authorization": "Bot fixture",
            "User-Agent": f"DiscordBot (https://mapleagent.org, {__version__})",
        },
        {},
        "channel_id",
        "id",
        "234567890123456789",
    ),
    (
        chat.googlechat,
        _SPACE,
        "chat.googleapis.com",
        f"/v1/spaces/{_SPACE}/messages",
        {"text": _TEXT},
        _BEARER,
        {},
        None,
        "name",
        f"spaces/{_SPACE}/messages/abc.abc",
    ),
    (
        chat.webex,
        _ROOM,
        "webexapis.com",
        "/v1/messages",
        {"roomId": _ROOM, "text": _TEXT},
        _BEARER,
        {},
        "roomId",
        "id",
        "Y2lzY29zcA==",
    ),
]


@pytest.mark.parametrize(
    "factory,target,host,path,payload,headers,options,destination,key,identifier",
    _CASES,
)
def test_chat(
    factory: Callable[..., Operation],
    target: str,
    host: str,
    path: str,
    payload: Dict[str, object],
    headers: Dict[str, str],
    options: Dict[str, int],
    destination: Optional[str],
    key: str,
    identifier: str,
) -> None:
    args = {"recipient": target, "text": _TEXT}
    reply: Dict[str, object] = {key: identifier, "unknown": "private"}
    if destination:
        reply[destination] = target
    if factory is chat.slack:
        reply["ok"] = True
    with patch.object(chat, "post", return_value=reply) as post:
        for bad in ("", target + "/../x", target + "?x", target + "%2f", target + "\n"):
            with pytest.raises(ConnectError, match="invalid"):
                factory([bad])
        op = factory([target])
        assert op.approval and op.name == factory.__name__ + ".send"
        assert op.credential == factory.__name__
        assert factory([target], credential="other").credential == "other"
        with pytest.raises(ConnectError, match="invalid"):
            op.handler(dict(args, recipient="elsewhere"), "fixture")
        with pytest.raises(ConnectError, match="failed"):
            op.handler(args, "fixture\r\n")
        post.assert_not_called()
        assert op.handler(args, "fixture") == {
            "status": "accepted",
            "message_id": identifier,
        }
        post.assert_called_once_with(host, path, payload, headers, **options)

        wrong = reply.copy()
        if destination:
            wrong[destination] = "another"
        else:
            wrong[key] = "spaces/other/messages/abc.abc"
        invalid_ids: Tuple[object, ...] = (None, 1, [], "", "a/b")
        failures = [
            {},
            wrong,
            *[{**reply, key: value} for value in invalid_ids],
        ]
        if factory is chat.slack:
            failures.extend([dict(reply, ok=False), dict(reply, ok=1)])
        for bad_reply in failures:
            post.reset_mock()
            post.return_value = bad_reply
            with pytest.raises(ConnectError, match="failed"):
                op.handler(args, "fixture")
            post.assert_called_once()


@pytest.mark.parametrize(
    "text", ["<users/all>", "<users/123>", '<chat-user data-user="users/all">']
)
def test_googlechat_refuses_mentions(text: str) -> None:
    with patch.object(chat, "post") as post:
        with pytest.raises(ConnectError, match="invalid"):
            chat.googlechat([_SPACE]).handler(
                {"recipient": _SPACE, "text": text}, "fixture"
            )
        post.assert_not_called()
