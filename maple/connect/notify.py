# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-attempt push notifications for dispatch through the trusted Gateway.

Invalid allowlists raise ConnectError("invalid"). An accepted ID identifies a
message, request or ticket. Delivery remains unconfirmed even on success.
Do not retry a failed send automatically.

https://developers.line.biz/en/reference/messaging-api/#send-push-message
https://pushover.net/api
https://docs.pushbullet.com/
https://docs.ntfy.sh/publish/
https://docs.expo.dev/push-notifications/sending-notifications/
"""

from typing import Dict, Iterable

from .contract import ConnectError, Operation
from .outbound import accepted, post, sender

__all__ = ["line", "pushover", "pushbullet", "ntfy", "expo"]


def _receipt(identifier: object) -> Dict[str, str]:
    if not isinstance(identifier, str):
        raise ConnectError("failed")
    return accepted(identifier)


def line(recipients: Iterable[str], *, credential: str = "line") -> Operation:
    """Allow LINE user IDs only. Supply a channel access token at dispatch."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "api.line.me",
            "/v2/bot/message/push",
            {"to": recipient, "messages": [{"type": "text", "text": text}]},
            {"Authorization": f"Bearer {secret}"},
        )
        sent = reply.get("sentMessages")
        if (
            not isinstance(sent, list)
            or len(sent) != 1
            or not isinstance(sent[0], dict)
        ):
            raise ConnectError("failed")
        return _receipt(sent[0].get("id"))

    return sender("line", recipients, r"U[0-9a-f]{32}", deliver, credential)


def pushover(recipients: Iterable[str], *, credential: str = "pushover") -> Operation:
    """Allow verified individual user keys. Group keys have the same format."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "api.pushover.net",
            "/1/messages.json",
            {"token": secret, "user": recipient, "message": text},
            {},
            form=True,
        )
        if (
            type(reply.get("status")) is not int
            or reply["status"] != 1
            or "errors" in reply
        ):
            raise ConnectError("failed")
        return _receipt(reply.get("request"))

    return sender("pushover", recipients, r"[A-Za-z0-9]{30}", deliver, credential)


def pushbullet(
    recipients: Iterable[str], *, credential: str = "pushbullet"
) -> Operation:
    """Allow individual Pushbullet device IDs for note pushes."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "api.pushbullet.com",
            "/v2/pushes",
            {"device_iden": recipient, "type": "note", "body": text},
            {"Access-Token": secret},
        )
        if (
            reply.get("target_device_iden") != recipient
            or reply.get("active") is not True
            or reply.get("type") != "note"
        ):
            raise ConnectError("failed")
        return _receipt(reply.get("iden"))

    return sender(
        "pushbullet", recipients, r"[A-Za-z0-9_-]{1,128}", deliver, credential
    )


def ntfy(recipients: Iterable[str], *, credential: str = "ntfy") -> Operation:
    """Allow ntfy.sh topics. Operators must control subscriber access."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "ntfy.sh",
            "/",
            {"topic": recipient, "message": text},
            {"Authorization": f"Bearer {secret}"},
        )
        if reply.get("topic") != recipient or reply.get("event") != "message":
            raise ConnectError("failed")
        return _receipt(reply.get("id"))

    return sender("ntfy", recipients, r"[A-Za-z0-9_-]{1,64}", deliver, credential)


def expo(recipients: Iterable[str], *, credential: str = "expo") -> Operation:
    """Allow single Expo or legacy Exponent push tokens with an access token."""

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "exp.host",
            "/--/api/v2/push/send",
            {"to": recipient, "body": text},
            {"Authorization": f"Bearer {secret}"},
        )
        ticket = reply.get("data")
        if (
            "errors" in reply
            or not isinstance(ticket, dict)
            or ticket.get("status") != "ok"
        ):
            raise ConnectError("failed")
        return _receipt(ticket.get("id"))

    return sender(
        "expo",
        recipients,
        r"Expo(?:nent)?PushToken\[[A-Za-z0-9_-]{1,256}\]",
        deliver,
        credential,
    )
