# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy
# (Mahesh Vaikri)
#
# This file is part of MAPLE - Multi Agent Protocol Language Engine.
#
# MAPLE - Multi Agent Protocol Language Engine is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.
# MAPLE - Multi Agent Protocol Language Engine is distributed in the hope that
# it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details. You should have received a copy of
# the GNU Affero General Public License along with MAPLE - Multi Agent Protocol
# Language Engine. If not, see <https://www.gnu.org/licenses/>.
"""Opt-in, directed Core NATS over mTLS. Requires the ACLs in docs/secure-nats.md."""

from __future__ import annotations

import asyncio
import inspect
import json
import math
import re
import ssl
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import TYPE_CHECKING, Any, Iterable
from urllib.parse import urlsplit

from cryptography import x509
from cryptography.x509.oid import NameOID

from ..core.message import Message
from ..error.types import SecurityError
from ..security.separation import SeparationOfDutiesPolicy

if TYPE_CHECKING:
    from nats.aio.client import Client
    from nats.aio.subscription import Subscription

__all__ = ["Link", "SecureNats", "broker_config"]

_LIMIT = 256 * 1024
_TIMEOUT = 5
_HOST = r"[a-zA-Z0-9.-]{1,253}"


@dataclass(frozen=True)
class Link:
    """An explicit, one-way grant. The link ID is public routing data."""

    sender: str
    receiver: str
    link_id: str

    def __post_init__(self) -> None:
        for token in (self.sender, self.receiver, self.link_id):
            if not isinstance(token, str) or not re.fullmatch(
                r"[a-zA-Z0-9_-]{1,64}", token
            ):
                raise ValueError("Invalid secure NATS link token")
        if self.sender == self.receiver:
            raise ValueError("Links must connect distinct peers")

    @property
    def subject(self) -> str:
        """Exact subject shared by client subscriptions and server ACLs."""
        return f"maple.secure.v1.{self.sender}.{self.receiver}.{self.link_id}"


def broker_config(
    links: Iterable[Link],
    *,
    host: str,
    port: int,
    ca_file: Path,
    cert_file: Path,
    key_file: Path,
) -> str:
    """Generate standalone nats-server configuration. Treat file paths as trusted."""
    edges = sorted(set(links), key=lambda edge: edge.subject)
    if (
        not edges
        or not re.fullmatch(_HOST, host)
        or type(port) is not int
        or not 1 <= port <= 65535
    ):
        raise ValueError("Expected links and a valid broker address")
    users = []
    for name in sorted({e.sender for e in edges} | {e.receiver for e in edges}):
        outgoing = [e.subject for e in edges if e.sender == name]
        incoming = [e.subject for e in edges if e.receiver == name]
        users.append(
            {
                "user": f"CN={name}",
                "permissions": {
                    "publish": {"allow": outgoing} if outgoing else {"deny": [">"]},
                    "subscribe": {"allow": incoming} if incoming else {"deny": [">"]},
                },
            }
        )
    return json.dumps(
        {
            "host": host,
            "port": port,
            "max_payload": _LIMIT,
            "tls": {
                "cert_file": str(cert_file),
                "key_file": str(key_file),
                "ca_file": str(ca_file),
                "verify_and_map": True,
                "handshake_first": True,
            },
            "authorization": {"users": users},
        },
        indent=2,
    )


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("Duplicate key")
    return fields


def _validate_json(value: Any, depth: int = 0) -> None:
    if depth > 64:
        raise ValueError("Envelope too deep")
    if isinstance(value, dict):
        for key, item in value.items():
            key.encode("utf-8")
            _validate_json(item, depth + 1)
    elif isinstance(value, list):
        for item in value:
            _validate_json(item, depth + 1)
    elif isinstance(value, str):
        value.encode("utf-8")
    elif isinstance(value, float) and not math.isfinite(value):
        raise ValueError("Non-finite number")


def _checked(data: bytes, link: Link, policy: SeparationOfDutiesPolicy) -> Message:
    """Check the actual wire snapshot on both sides, before exposing a Message."""
    if len(data) > _LIMIT:
        raise SecurityError("Secure envelope too large")
    try:
        obj = json.loads(data.decode("utf-8"), object_pairs_hook=_unique)
        # Valid UTF-8 can still contain JSON escapes for unpaired surrogates.
        _validate_json(obj)
        if not isinstance(obj, dict) or not isinstance(obj.get("header"), dict):
            raise ValueError
        msg = Message.from_dict(obj)
        if (
            msg.to_dict() != obj
            or not isinstance(msg.payload, dict)
            or not isinstance(msg.metadata, dict)
        ):
            raise ValueError
    except (TypeError, ValueError, AttributeError, RecursionError, OverflowError):
        raise SecurityError("Malformed secure envelope") from None
    if (msg.sender, msg.receiver, msg.get_link_id()) != (
        link.sender,
        link.receiver,
        link.link_id,
    ):
        raise SecurityError("Envelope does not match authenticated route")
    if policy.authorize_send(msg).is_err():
        raise SecurityError("Separation policy denied envelope")
    return msg


class SecureNats:
    """One agent, one event loop. Use as an async context manager, no retries."""

    def __init__(
        self,
        agent_id: str,
        links: Iterable[Link],
        policy: SeparationOfDutiesPolicy,
        *,
        url: str,
        ca_file: Path,
        cert_file: Path,
        key_file: Path,
    ) -> None:
        if (
            not re.fullmatch(rf"tls://{_HOST}:[0-9]{{1,5}}", url)
            or not urlsplit(url).port
        ):
            raise ValueError("Expected tls://host:port")
        edges = tuple(links)
        self._incoming = frozenset(link for link in edges if link.receiver == agent_id)
        self._outgoing = frozenset(link for link in edges if link.sender == agent_id)
        if not self._incoming and not self._outgoing:
            raise ValueError("No links for agent")
        if not isinstance(policy, SeparationOfDutiesPolicy):
            raise ValueError("A separation policy is required")
        self._policy = policy
        self._agent = agent_id
        self._url = url
        self._ca, self._cert, self._key = ca_file, cert_file, key_file
        self._nc: Client | None = None
        self._subs: dict[Link, Subscription] = {}
        self._failed = False

    def _tls(self) -> ssl.SSLContext:
        cert = x509.load_pem_x509_certificate(Path(self._cert).read_bytes())
        expected = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, self._agent)])
        if cert.subject != expected or any(
            isinstance(ext.value, x509.SubjectAlternativeName)
            for ext in cert.extensions
        ):
            raise SecurityError("Expected a CN-only client certificate for agent")
        context = ssl.create_default_context(cafile=str(self._ca))
        context.load_cert_chain(str(self._cert), str(self._key))
        return context

    async def _on_error(self, error: Exception) -> None:
        # NATS reports permissions violations asynchronously, before a flush PONG.
        self._failed = True

    def _client(self) -> Client:
        if self._failed:
            raise SecurityError("Secure NATS session failed")
        if self._nc is None or not self._nc.is_connected:
            raise RuntimeError("Secure NATS session is not open")
        return self._nc

    async def __aenter__(self) -> SecureNats:
        from nats.aio.client import Client

        if self._nc is not None:
            raise RuntimeError("Secure NATS session already used")
        if "tls_handshake_first" not in inspect.signature(Client.connect).parameters:
            raise SecurityError("Install nats-py with tls_handshake_first support")
        context = self._tls()
        self._nc = Client()
        try:
            await asyncio.wait_for(
                self._nc.connect(
                    self._url,
                    tls=context,
                    tls_handshake_first=True,
                    allow_reconnect=False,
                    error_cb=self._on_error,
                ),
                _TIMEOUT,
            )
            for link in self._incoming:
                self._subs[link] = await self._nc.subscribe(
                    link.subject, pending_msgs_limit=128, pending_bytes_limit=4 * _LIMIT
                )
            await self._nc.flush(timeout=_TIMEOUT)
            self._client()
        except BaseException:
            await self._nc.close()
            raise
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._nc is not None:
            await self._nc.close()

    async def send(self, message: Message) -> None:
        """Publish once, flushing through the broker. No delivery acknowledgement."""
        try:
            link = Link(
                message.sender or "",
                message.receiver or "",
                message.get_link_id() or "",
            )
        except (ValueError, AttributeError, TypeError):
            raise SecurityError("Invalid secure route") from None
        if link not in self._outgoing:
            raise SecurityError("No outgoing grant")
        try:
            wire = message.to_json().encode("utf-8")
        except (TypeError, ValueError, AttributeError, RecursionError, OverflowError):
            raise SecurityError("Malformed secure envelope") from None
        _checked(wire, link, self._policy)
        client = self._client()
        await asyncio.wait_for(client.publish(link.subject, wire), _TIMEOUT)
        await client.flush(timeout=_TIMEOUT)
        self._client()

    async def receive(self, link: Link, *, timeout: float = _TIMEOUT) -> Message:
        """Consume one message. Invalid frames are discarded and raise SecurityError."""
        if link not in self._incoming:
            raise SecurityError("No incoming grant")
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("Expected a positive finite timeout")
        self._client()
        frame = await self._subs[link].next_msg(timeout=timeout)
        self._client()
        if frame.subject != link.subject:
            raise SecurityError("Unexpected secure subject")
        return _checked(frame.data, link, self._policy)
