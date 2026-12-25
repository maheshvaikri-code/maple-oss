# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Approved chat sends via Gateway. No retries, including on uncertain outcomes.

https://docs.slack.dev/reference/methods/chat.postMessage/
https://learn.microsoft.com/en-us/graph/api/chat-post-messages?view=graph-rest-1.0
https://docs.discord.com/developers/resources/message
https://docs.discord.com/developers/reference
https://developers.google.com/workspace/chat/api/reference/rest/v1/spaces.messages/create
https://developers.google.com/workspace/chat/format-messages
https://developer.webex.com/messaging/docs/api/v1/messages/create-a-message
https://developer.webex.com/docs/create-spaces-add-participants-post-messages-from-postman
"""

import re
from html import escape
from typing import Dict, Iterable

from maple import __version__

from .contract import ConnectError, Operation
from .messaging import _matches
from .outbound import accepted, post, sender

__all__ = ["slack", "teams", "discord", "googlechat", "webex"]

_SNOWFLAKE = r"[1-9][0-9]{0,19}"
_WEBEX_ID = r"[a-zA-Z0-9_-]{1,510}={0,2}"


def slack(recipients: Iterable[str], *, credential: str = "slack") -> Operation:
    """Register Slack channel IDs with a chat:write bearer token alias."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "slack.com",
            "/api/chat.postMessage",
            {
                "channel": recipient,
                "text": escape(text, quote=False),
                "mrkdwn": False,
                "parse": "none",
                "unfurl_links": False,
                "unfurl_media": False,
            },
            {"Authorization": f"Bearer {secret}"},
        )
        if (
            reply.get("ok") is not True
            or reply.get("channel") != recipient
            or not _matches(r"[0-9]{1,16}\.[0-9]{6}", reply.get("ts"))
        ):
            raise ConnectError("failed")
        return accepted(reply["ts"])

    return sender("slack", recipients, r"[CG][A-Z0-9]{1,31}", deliver, credential)


def teams(recipients: Iterable[str], *, credential: str = "teams") -> Operation:
    """Register Teams chat IDs with a delegated Graph bearer token alias."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "graph.microsoft.com",
            f"/v1.0/chats/{recipient}/messages",
            {"body": {"contentType": "text", "content": text}},
            {"Authorization": f"Bearer {secret}"},
            status=201,
        )
        if reply.get("chatId") != recipient or not _matches(
            r"[0-9]{1,32}", reply.get("id")
        ):
            raise ConnectError("failed")
        return accepted(reply["id"])

    pattern = r"19:[a-zA-Z0-9_=-]{1,256}@(?:thread\.(?:v2|tacv2)|unq\.gbl\.spaces)"
    return sender("teams", recipients, pattern, deliver, credential)


def discord(recipients: Iterable[str], *, credential: str = "discord") -> Operation:
    """Register decimal Discord channel IDs with a bot token alias."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "discord.com",
            f"/api/v10/channels/{recipient}/messages",
            {"content": text, "allowed_mentions": {"parse": []}},
            {
                "Authorization": f"Bot {secret}",
                "User-Agent": f"DiscordBot (https://mapleagent.org, {__version__})",
            },
        )
        if reply.get("channel_id") != recipient or not _matches(
            _SNOWFLAKE, reply.get("id")
        ):
            raise ConnectError("failed")
        return accepted(reply["id"])

    return sender("discord", recipients, _SNOWFLAKE, deliver, credential)


def googlechat(
    recipients: Iterable[str], *, credential: str = "googlechat"
) -> Operation:
    """Register bare space IDs with a Chat bearer token alias. Reject mentions."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        if re.search(r"<\s*(?:users\s*/|chat-user\b)", text, re.IGNORECASE):
            raise ConnectError("invalid")
        reply = post(
            "chat.googleapis.com",
            f"/v1/spaces/{recipient}/messages",
            {"text": text},
            {"Authorization": f"Bearer {secret}"},
        )
        pattern = rf"spaces/{recipient}/messages/[a-zA-Z0-9_-]+(?:\.[a-zA-Z0-9_-]+)?"
        if not _matches(pattern, reply.get("name")):
            raise ConnectError("failed")
        return accepted(reply["name"])

    return sender(
        "googlechat", recipients, r"[a-zA-Z0-9_-]{1,128}", deliver, credential
    )


def webex(recipients: Iterable[str], *, credential: str = "webex") -> Operation:
    """Register Webex room IDs with a messaging bearer token alias."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "webexapis.com",
            "/v1/messages",
            {"roomId": recipient, "text": text},
            {"Authorization": f"Bearer {secret}"},
        )
        if reply.get("roomId") != recipient or not _matches(_WEBEX_ID, reply.get("id")):
            raise ConnectError("failed")
        return accepted(reply["id"])

    return sender("webex", recipients, _WEBEX_ID, deliver, credential)
