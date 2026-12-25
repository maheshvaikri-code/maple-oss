"""Offline provider contracts at the Connect gateway boundary."""

import json
from typing import Iterator
from unittest.mock import Mock, patch

import pytest

from maple.connect.contract import ConnectError
from maple.connect.gateway import Gateway
from maple.connect.messaging import telegram, whatsapp

PHONE = "15550101000"
CHAT = "-1001234567890"
SENDER = "12345678901234"
TEXT = "Private fixture ☃ <b>plain</b> https://example.invalid"
WA_REPLY = {
    "messaging_product": "whatsapp",
    "contacts": [{"input": PHONE, "wa_id": PHONE}],
    "messages": [{"id": "wamid.fixture"}],
}
TG_RESULT = {"message_id": 42, "chat": {"id": int(CHAT)}, "text": TEXT}
TG_REPLY = {"ok": True, "result": TG_RESULT}


@pytest.fixture(autouse=True)
def https() -> Iterator[Mock]:
    with patch("maple.connect.messaging.HTTPSConnection", autospec=True) as connection:
        response = connection.return_value.getresponse.return_value
        response.status = 200
        response.getheader.side_effect = {
            "Content-Type": "application/json; charset=utf-8"
        }.get
        yield connection


@pytest.mark.parametrize(
    "recipient", ["", "0", "+15550101000", "１２３４５６７８９", "1/2"]
)
def test_invalid_allowlist_rejected(recipient: str, https: Mock) -> None:
    with pytest.raises(ConnectError):
        whatsapp(SENDER, "v23.0", [recipient])
    with pytest.raises(ConnectError):
        telegram([recipient])
    https.assert_not_called()


def test_host_cannot_override_graph_route(https: Mock) -> None:
    for sender, version in [(SENDER + "?x", "v23.0"), (SENDER, "v23.0/..")]:
        with pytest.raises(ConnectError):
            whatsapp(sender, version, [PHONE])
    https.assert_not_called()


@pytest.mark.parametrize("provider", ["telegram", "whatsapp"])
class TestMessaging:
    @pytest.fixture(autouse=True)
    def setup(self, provider: str, https: Mock) -> None:
        self.bot = provider == "telegram"
        recipients = [CHAT if self.bot else PHONE]
        operation = (
            telegram(recipients) if self.bot else whatsapp(SENDER, "v23.0", recipients)
        )
        self.args = {"recipient": recipients[0], "text": TEXT}
        self.other = "15550101001"
        recipients.append(self.other)
        self.grant = ("tenant", "agent", provider + ".send")
        self.token = "123456:fake_bot" if self.bot else "fake_access"
        self.resolve = Mock(return_value=self.token)
        self.approve = Mock(return_value=True)
        self.audit = Mock(return_value=None)
        self.gateway = Gateway(
            [operation],
            [self.grant],
            audit=self.audit,
            approve=self.approve,
            resolve=self.resolve,
        )
        https.assert_not_called()
        self.connection = https.return_value
        self.response = self.connection.getresponse.return_value
        self.response.read.return_value = json.dumps(
            TG_REPLY if self.bot else WA_REPLY
        ).encode()

    def test_grant_and_confirmation_required(self, https: Mock) -> None:
        with pytest.raises(ConnectError, match="denied"):
            self.gateway.call("other", *self.grant[1:], self.args)
        self.approve.assert_not_called()
        self.approve.return_value = False
        with pytest.raises(ConnectError, match="denied"):
            self.gateway.call(*self.grant, self.args)
        self.approve.assert_called_once_with(*self.grant, self.args)
        self.resolve.assert_not_called()
        https.assert_not_called()

    def test_invalid_payload_or_credential_never_sent(self, https: Mock) -> None:
        for change in [
            {"recipient": self.other},
            {"recipient": self.args["recipient"] + " "},
            {"text": ""},
            {"text": "a\x00b"},
            {"text": "x" * 1025},
            {"url": "https://example.invalid"},
        ]:
            with pytest.raises(ConnectError):
                self.gateway.call(*self.grant, {**self.args, **change})
        self.resolve.return_value = self.token + "\r\nX: unsafe"
        with pytest.raises(ConnectError):
            self.gateway.call(*self.grant, self.args)
        https.assert_not_called()

    @pytest.mark.parametrize("text", [TEXT, "x" * 1023, "x" * 1024])
    def test_approved_plain_text(self, text: str, provider: str, https: Mock) -> None:
        self.args["text"] = text
        result = self.gateway.call(*self.grant, self.args)
        assert result == {
            "status": "accepted",
            "message_id": "42" if self.bot else "wamid.fixture",
        }
        self.resolve.assert_called_once_with("tenant", provider)
        https.assert_called_once()
        assert https.call_args.args[0] == (
            "api.telegram.org" if self.bot else "graph.facebook.com"
        )
        assert https.call_args.kwargs["timeout"] > 0
        self.connection.request.assert_called_once()
        request = self.connection.request.call_args
        assert request.args == (
            "POST",
            (
                f"/bot{self.token}/sendMessage"
                if self.bot
                else f"/v23.0/{SENDER}/messages"
            ),
        )
        headers = request.kwargs["headers"]
        assert headers["Content-Type"].startswith("application/json")
        body = request.kwargs["body"]
        assert isinstance(body, bytes)
        if self.bot:
            assert self.token not in repr(headers)
            assert json.loads(body) == {
                "chat_id": int(CHAT),
                "text": text,
                "link_preview_options": {"is_disabled": True},
            }
        else:
            assert headers["Authorization"] == f"Bearer {self.token}"
            assert json.loads(body) == {
                "messaging_product": "whatsapp",
                "to": PHONE,
                "type": "text",
                "text": {"preview_url": False, "body": text},
            }
        self.response.read.assert_called_once_with(65537)
        self.connection.close.assert_called_once()
        self.approve.return_value = False
        with pytest.raises(ConnectError, match="denied"):
            self.gateway.call(*self.grant, self.args)
        self.connection.request.assert_called_once()
        self.check_redaction(text)

    def check_redaction(self, text: str) -> None:
        for private in [self.token, self.args["recipient"], text]:
            assert private not in repr(self.audit.call_args_list)

    @pytest.mark.parametrize(
        "fault",
        [
            "redirect",
            "busy",
            "timeout",
            "broken",
            "oversized",
            "duplicate",
            "truncated",
            "wrong_type",
            "rejected",
            "rejected_status",
            "bad_id",
            "wrong_recipient",
        ],
    )
    def test_uncertain_outcome_fails_once(self, fault: str, https: Mock) -> None:
        if fault == "redirect":
            self.response.status = 307
        elif fault == "busy":
            self.response.status = 429
        elif fault == "timeout":
            self.response.read.side_effect = TimeoutError(self.token + TEXT)
        elif fault == "broken":
            self.response.read.return_value = b"{"
        elif fault == "duplicate":
            self.response.read.return_value = (
                b'{"ok":false,"ok":true,' + self.response.read.return_value[1:]
            )
        elif fault == "truncated":
            self.response.getheader.side_effect = {
                "Content-Type": "application/json",
                "Content-Length": "65536",
            }.get
        elif fault == "wrong_type":
            self.response.getheader.side_effect = {"Content-Type": "text/html"}.get
        elif fault == "oversized":
            self.response.read.return_value = self.response.read.return_value.ljust(
                65537
            )
        else:
            if fault == "rejected":
                reply = (
                    {**TG_REPLY, "ok": False}
                    if self.bot
                    else {**WA_REPLY, "messaging_product": "other"}
                )
            elif fault == "rejected_status":
                reply = (
                    {**TG_REPLY, "ok": 1}
                    if self.bot
                    else {
                        **WA_REPLY,
                        "messages": [
                            {"id": "wamid.fixture", "message_status": "rejected"}
                        ],
                    }
                )
            elif fault == "bad_id":
                reply = (
                    {"ok": True, "result": {**TG_RESULT, "message_id": True}}
                    if self.bot
                    else {**WA_REPLY, "messages": [{"id": TEXT}]}
                )
            else:
                reply = (
                    {"ok": True, "result": {**TG_RESULT, "chat": {"id": 1}}}
                    if self.bot
                    else {
                        **WA_REPLY,
                        "contacts": [{"input": self.other, "wa_id": self.other}],
                    }
                )
            self.response.read.return_value = json.dumps(reply).encode()
        with pytest.raises(ConnectError, match="^failed$") as failure:
            self.gateway.call(*self.grant, self.args)
        assert failure.value.__context__ is None
        self.check_redaction(TEXT)
        https.assert_called_once()
        self.connection.request.assert_called_once()
        self.connection.close.assert_called_once()
