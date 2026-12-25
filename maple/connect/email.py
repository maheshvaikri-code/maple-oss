# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Approved single-recipient plain text email. Dispatch only through Gateway.

Each factory fixes the sender and printable subject (1–255 characters).
Configure bare ASCII addresses and a credential authorized for that sender.
One non-idempotent attempt returns acceptance, never proof of delivery.
ConnectError codes are invalid for bad input and failed for provider errors.

https://developers.google.com/workspace/gmail/api/reference/rest/v1/users.messages/send
https://developers.google.com/workspace/gmail/api/guides/sending
https://learn.microsoft.com/en-us/graph/api/user-sendmail?view=graph-rest-1.0
https://www.twilio.com/docs/sendgrid/api-reference/mail-send/mail-send
https://postmarkapp.com/developer/api/email-api
https://resend.com/docs/api-reference/emails/send-email
"""

import re
from base64 import urlsafe_b64encode
from email.message import EmailMessage
from email.policy import SMTP
from typing import Dict, Iterable

from .contract import ConnectError, Operation
from .outbound import accepted, post, sender

__all__ = ["gmail", "outlook", "sendgrid", "postmark", "resend"]

# Deliberately narrow subset: no names, comments, quoted strings or groups.
_LABEL = r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?"
_ADDRESS = (
    r"(?=.{1,254}\Z)(?=.{1,64}@)[a-zA-Z0-9_+-]+(?:\.[a-zA-Z0-9_+-]+)*@"
    rf"(?:{_LABEL}\.)+{_LABEL}"
)


def _validate(sender_address: str, subject: str) -> None:
    if (
        type(sender_address) is not str
        or not re.fullmatch(_ADDRESS, sender_address)
        or type(subject) is not str
        or not 1 <= len(subject) <= 255
        or not subject.isprintable()
        or subject.strip() != subject
        or "=?" in subject
    ):
        raise ConnectError("invalid")


def _receipt(message_id: object) -> Dict[str, str]:
    if not isinstance(message_id, str):
        raise ConnectError("failed")
    return accepted(message_id)


def gmail(
    sender_address: str,
    subject: str,
    recipients: Iterable[str],
    *,
    credential: str = "gmail",
) -> Operation:
    """Configure gmail.send using the mailbox's OAuth access token."""
    _validate(sender_address, subject)

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        msg = EmailMessage(policy=SMTP)
        msg["From"] = sender_address
        msg["To"] = recipient
        msg["Subject"] = subject
        msg.set_content(text, charset="utf-8", cte="base64")
        reply = post(
            "gmail.googleapis.com",
            "/gmail/v1/users/me/messages/send",
            {"raw": urlsafe_b64encode(msg.as_bytes()).decode("ascii")},
            {"Authorization": f"Bearer {secret}"},
        )
        return _receipt(reply.get("id"))

    return sender("gmail", recipients, _ADDRESS, deliver, credential)


def outlook(
    sender_address: str,
    subject: str,
    recipients: Iterable[str],
    *,
    credential: str = "outlook",
) -> Operation:
    """Configure outlook.send using a delegated Microsoft Graph Mail.Send token."""
    _validate(sender_address, subject)

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        message = {
            "from": {"emailAddress": {"address": sender_address}},
            "toRecipients": [{"emailAddress": {"address": recipient}}],
            "subject": subject,
            "body": {"contentType": "Text", "content": text},
        }
        post(
            "graph.microsoft.com",
            "/v1.0/me/sendMail",
            {"message": message},
            {"Authorization": f"Bearer {secret}"},
            status=202,
            empty=True,
        )
        return accepted()

    return sender("outlook", recipients, _ADDRESS, deliver, credential)


def sendgrid(
    sender_address: str,
    subject: str,
    recipients: Iterable[str],
    *,
    credential: str = "sendgrid",
) -> Operation:
    """Configure sendgrid.send with a global SendGrid mail send API key."""
    _validate(sender_address, subject)

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        post(
            "api.sendgrid.com",
            "/v3/mail/send",
            {
                "from": {"email": sender_address},
                "personalizations": [{"to": [{"email": recipient}]}],
                "subject": subject,
                "content": [{"type": "text/plain", "value": text}],
            },
            {"Authorization": f"Bearer {secret}"},
            status=202,
            empty=True,
        )
        return accepted()

    return sender("sendgrid", recipients, _ADDRESS, deliver, credential)


def postmark(
    sender_address: str,
    subject: str,
    recipients: Iterable[str],
    *,
    credential: str = "postmark",
) -> Operation:
    """Configure postmark.send with a Postmark server token."""
    _validate(sender_address, subject)

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "api.postmarkapp.com",
            "/email",
            {
                "From": sender_address,
                "To": recipient,
                "Subject": subject,
                "TextBody": text,
            },
            {"Accept": "application/json", "X-Postmark-Server-Token": secret},
        )
        code = reply.get("ErrorCode")
        if type(code) is not int or code != 0:
            raise ConnectError("failed")
        return _receipt(reply.get("MessageID"))

    return sender("postmark", recipients, _ADDRESS, deliver, credential)


def resend(
    sender_address: str,
    subject: str,
    recipients: Iterable[str],
    *,
    credential: str = "resend",
) -> Operation:
    """Configure resend.send with a Resend sending API key."""
    _validate(sender_address, subject)

    def deliver(recipient: str, text: str, secret: str) -> Dict[str, str]:
        reply = post(
            "api.resend.com",
            "/emails",
            {
                "from": sender_address,
                "to": [recipient],
                "subject": subject,
                "text": text,
            },
            {"Authorization": f"Bearer {secret}", "User-Agent": "maple-connect"},
        )
        return _receipt(reply.get("id"))

    return sender("resend", recipients, _ADDRESS, deliver, credential)
