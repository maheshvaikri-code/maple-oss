# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-tenant RunServer with client certificates and bound access tokens."""

from __future__ import annotations

import re
import ssl
from pathlib import Path
from typing import Any, Dict, Tuple

from ..security.access_policy import AccessPolicy
from ..security.access_token import AccessTokens, Identity, _object
from .server import (
    Principal,
    RunServer,
    WorkflowRegistry,
    _error,
    _extract_bearer_token,
    _MAPLEHTTPServer,
    _RequestHandler,
    _required_scope,
)


class _TLSListener(_MAPLEHTTPServer):
    def finish_request(self, request: Any, client_address: Any) -> None:
        # Handshake in the worker thread so a stalled peer cannot block accept.
        request.settimeout(10)
        try:
            with self.application._tls.wrap_socket(request, server_side=True) as peer:
                super().finish_request(peer, client_address)
        except OSError:
            # A failed handshake or disconnected peer has no HTTP response channel.
            return


class _EnterpriseHandler(_RequestHandler):
    _identity: Identity
    _body: Dict[str, Any]

    def _authorize(self) -> bool:
        values = self.headers.get_all("Authorization", [])
        token = _extract_bearer_token(values[0]) if len(values) == 1 else None
        if token and isinstance(self.connection, ssl.SSLSocket):
            try:
                peer = self.connection.getpeercert(binary_form=True)
                identity = self.server.application._tokens.verify(token, peer)
                self._request_principal = Principal(identity.subject, identity.scopes)
                self._identity = identity
                return True
            except ValueError:
                pass
        self._discard_bounded_request_body()
        self._write_json(
            401,
            {"error": _error("UNAUTHORIZED", "Valid client credentials required.")},
            extra_headers={"WWW-Authenticate": "Bearer"},
        )
        return False

    def _deny(self) -> bool:
        self._discard_bounded_request_body()
        self._write_error(403, _error("FORBIDDEN", "Operation not permitted."))
        return False

    def _authorize_scope(self, method: str, path: Tuple[str, ...]) -> bool:
        scope = _required_scope(method, path)
        policy = self.server.application._policy
        if scope is None or not policy.authorize(
            self._identity, method, path, scope, record=False
        ):
            return self._deny()
        lengths = self.headers.get_all("Content-Length", [])
        if "Transfer-Encoding" in self.headers or len(lengths) > 1:
            raise ValueError("ambiguous framing")
        if method == "GET" and lengths and lengths != ["0"]:
            raise ValueError("unexpected body")
        if method == "POST":
            types = self.headers.get_all("Content-Type", [])
            if (
                len(lengths) != 1
                or not re.fullmatch(r"[0-9]{1,12}", lengths[0])
                or len(types) != 1
                or not re.fullmatch(
                    r'application/json(?:[ ]*;[ ]*charset=(?:utf-8|"utf-8"))?',
                    types[0].lower(),
                )
            ):
                self._discard_bounded_request_body()
                raise ValueError("invalid JSON framing")
            self._body = _object(self._read_body_bytes())
            if not self._bind_actor(path):
                return self._deny()
            # Credentials can expire or be revoked during a body read.
            if not self._authorize():
                return False
        if not policy.authorize(self._identity, method, path, scope, record=True):
            return self._deny()
        return True

    def _bind_actor(self, path: Tuple[str, ...]) -> bool:
        if len(path) != 4:
            return True
        if path[1] == "approvals" and path[3] == "decide":
            # A reviewer can decide the submitted action, never rewrite it.
            return set(self._body) == {"approved"}
        if path[1] == "interactions" and path[3] in ("respond", "reject", "continue"):
            subject = self._identity.subject
            if self._body.get("actor_id", subject) != subject:
                return False
            self._body["actor_id"] = subject
        return True

    def _discard_bounded_request_body(self, *, allow_oversized: bool = False) -> None:
        # Some inherited routes drain ignored bodies before dispatch. Once
        # admitted, the body was already consumed during the policy check.
        if not hasattr(self, "_body"):
            super()._discard_bounded_request_body(allow_oversized=allow_oversized)

    def _read_body(self) -> Dict[str, Any]:
        return self._body


class EnterpriseRunServer(RunServer):
    """Serve one isolated tenant over loopback HTTPS with mandatory mTLS.

    Supply separate stores and a registry per tenant. The policy must resolve
    live assignments and acknowledge admission before dispatch.
    """

    def __init__(
        self,
        registry: WorkflowRegistry,
        *,
        tokens: AccessTokens,
        policy: AccessPolicy,
        server_cert: Path,
        server_key: Path,
        client_ca: Path,
        **options: Any,
    ) -> None:
        if not isinstance(tokens, AccessTokens) or not isinstance(policy, AccessPolicy):
            raise TypeError("enterprise credentials and access policy required")
        if {"auth_token", "auth_principal", "auth_principal_resolver"} & options.keys():
            raise ValueError("enterprise authentication cannot be overridden")
        tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        tls.minimum_version = ssl.TLSVersion.TLSv1_2
        tls.verify_mode = ssl.CERT_REQUIRED
        tls.load_verify_locations(cafile=str(client_ca))
        tls.load_cert_chain(server_cert, server_key, password=b"")
        self._tls = tls
        self._tokens = tokens
        self._policy = policy
        # Ordinary bearer resolution must always fail without a verified peer.
        super().__init__(registry, auth_principal_resolver=lambda _: None, **options)

    def _create_server(self) -> _TLSListener:
        return _TLSListener((self.host, self.port), _EnterpriseHandler, self)

    @property
    def url(self) -> str:
        """Return the HTTPS endpoint for this listener."""
        return super().url.replace("http://", "https://", 1)
