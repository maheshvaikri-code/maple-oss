# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline conformance tests for the approved email operations."""

from base64 import urlsafe_b64decode
from email import policy
from email.parser import BytesParser
from typing import Callable, Dict
from unittest.mock import patch

import pytest

from maple.connect import email
from maple.connect.contract import ConnectError, Operation

FROM = "owner@example.org"
TO = "reader+alerts@example.org"
SUBJECT = "Résumé"
TEXT = "Hello ☕\nBcc: other@example.org"
ARGS = {"recipient": TO, "text": TEXT}
AUTH = {"Authorization": "Bearer fixture"}
FACTORIES = [email.gmail, email.outlook, email.sendgrid, email.postmark, email.resend]


@pytest.mark.parametrize("factory", FACTORIES)
def test_email_rejects_unsafe_config_and_unauthorized_recipient(
    factory: Callable[..., Operation],
) -> None:
    with patch.object(email, "post") as post:
        for bad in (
            TO + "\r\nCc: " + FROM,
            TO + "," + FROM,
            TO + ";" + FROM,
            "x <" + TO + ">",
            "ñ@example.org",
            "a..b@example.org",
            "a@-example.org",
            "a" * 65 + "@example.org",
        ):
            with pytest.raises(ConnectError, match="^invalid$"):
                factory(bad, SUBJECT, [TO])
            with pytest.raises(ConnectError, match="^invalid$"):
                factory(FROM, SUBJECT, [bad])
        for subject in (" ", "x\r\nBcc: " + TO, "\0", "x" * 256, "=?utf-8?q?=0A?="):
            with pytest.raises(ConnectError, match="^invalid$"):
                factory(FROM, subject, [TO])
        op = factory(FROM, SUBJECT, [TO], credential="alias")
        assert op.name == factory.__name__ + ".send"
        assert op.credential == "alias" and op.approval
        assert op.fields == ("recipient", "text")
        with pytest.raises(ConnectError, match="^invalid$"):
            op.handler(dict(ARGS, recipient=FROM), "fixture")
        with pytest.raises(ConnectError, match="^failed$"):
            op.handler(ARGS, "fixture\r\nX: 1")
        post.assert_not_called()


@pytest.mark.parametrize("factory", FACTORIES)
def test_email_transport_failure_never_retries(
    factory: Callable[..., Operation],
) -> None:
    op = factory(FROM, SUBJECT, [TO])
    assert op.credential == factory.__name__
    with patch.object(email, "post", side_effect=ConnectError("failed")) as post:
        with pytest.raises(ConnectError, match="^failed$"):
            op.handler(ARGS, "fixture")
        post.assert_called_once()


@pytest.mark.parametrize(
    "factory,reply",
    [
        (email.gmail, {}),
        (email.gmail, {"id": None}),
        (email.resend, {"id": "x\n"}),
        (email.postmark, {"ErrorCode": 1, "MessageID": "xyz"}),
        (email.postmark, {"ErrorCode": False, "MessageID": "xyz"}),
        (email.postmark, {"ErrorCode": 0}),
    ],
)
def test_email_invalid_receipt_fails_closed(
    factory: Callable[..., Operation], reply: Dict[str, object]
) -> None:
    with patch.object(email, "post", return_value=reply):
        with pytest.raises(ConnectError, match="^failed$"):
            factory(FROM, SUBJECT, [TO]).handler(ARGS, "fixture")


def test_gmail_mime_roundtrip() -> None:
    with patch.object(email, "post", return_value={"id": "123", "extra": TO}) as post:
        result = email.gmail(FROM, SUBJECT, [TO]).handler(ARGS, "fixture")
        assert result == {"status": "accepted", "message_id": "123"}
        payload = post.call_args.args[2]
        post.assert_called_once_with(
            "gmail.googleapis.com", "/gmail/v1/users/me/messages/send", payload, AUTH
        )
        msg = BytesParser(policy=policy.default).parsebytes(
            urlsafe_b64decode(payload["raw"])
        )
        assert (msg["From"], msg["To"], msg["Subject"]) == (FROM, TO, SUBJECT)
        assert not msg["Bcc"] and not msg["Cc"]
        assert msg.get_content_type() == "text/plain"
        assert msg.get_content().splitlines() == TEXT.splitlines()


def test_outlook_graph_request() -> None:
    with patch.object(email, "post", return_value={}) as post:
        assert email.outlook(FROM, SUBJECT, [TO]).handler(ARGS, "fixture") == {
            "status": "accepted"
        }
        post.assert_called_once_with(
            "graph.microsoft.com",
            "/v1.0/me/sendMail",
            {
                "message": {
                    "from": {"emailAddress": {"address": FROM}},
                    "toRecipients": [{"emailAddress": {"address": TO}}],
                    "subject": SUBJECT,
                    "body": {"contentType": "Text", "content": TEXT},
                }
            },
            AUTH,
            status=202,
            empty=True,
        )


def test_sendgrid_request() -> None:
    with patch.object(email, "post", return_value={}) as post:
        assert email.sendgrid(FROM, SUBJECT, [TO]).handler(ARGS, "fixture") == {
            "status": "accepted"
        }
        post.assert_called_once_with(
            "api.sendgrid.com",
            "/v3/mail/send",
            {
                "from": {"email": FROM},
                "personalizations": [{"to": [{"email": TO}]}],
                "subject": SUBJECT,
                "content": [{"type": "text/plain", "value": TEXT}],
            },
            AUTH,
            status=202,
            empty=True,
        )


def test_postmark_request() -> None:
    with patch.object(
        email, "post", return_value={"ErrorCode": 0, "MessageID": "abc"}
    ) as post:
        assert email.postmark(FROM, SUBJECT, [TO]).handler(ARGS, "fixture") == {
            "status": "accepted",
            "message_id": "abc",
        }
        post.assert_called_once_with(
            "api.postmarkapp.com",
            "/email",
            {"From": FROM, "To": TO, "Subject": SUBJECT, "TextBody": TEXT},
            {"Accept": "application/json", "X-Postmark-Server-Token": "fixture"},
        )


def test_resend_request() -> None:
    with patch.object(email, "post", return_value={"id": "abc"}) as post:
        assert email.resend(FROM, SUBJECT, [TO]).handler(ARGS, "fixture") == {
            "status": "accepted",
            "message_id": "abc",
        }
        post.assert_called_once_with(
            "api.resend.com",
            "/emails",
            {"from": FROM, "to": [TO], "subject": SUBJECT, "text": TEXT},
            {**AUTH, "User-Agent": "maple-connect"},
        )
