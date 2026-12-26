# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Explicit single-tenant federation over independently pinned issuers."""

from __future__ import annotations

import base64
from dataclasses import replace
from typing import Mapping

from cryptography.hazmat.primitives.asymmetric.rsa import RSAPublicKey

from .access_token import AccessTokens, Identity, _header, _object, is_identifier


class FederatedTokens(AccessTokens):
    """Bind exact (issuer, subject, client) triples to local actor/client pairs.

    Configuration is copied at construction. Retain the individual verifiers
    for key rotation and supply a live status provider for each issuer.
    """

    def __init__(
        self,
        *,
        tenant: str,
        audience: str,
        issuers: dict[str, AccessTokens],
        bindings: dict[tuple[str, str, str], tuple[str, str]],
    ) -> None:
        if (
            not is_identifier(tenant)
            or type(audience) is not str
            or type(issuers) is not dict
            or not issuers
            or type(bindings) is not dict
        ):
            raise ValueError("Invalid token federation configuration")
        self._tenant = tenant
        self._audience = audience
        self._issuers = issuers.copy()
        self._bindings = bindings.copy()
        for issuer, verifier in self._issuers.items():
            if (
                type(issuer) is not str
                or type(verifier) is not AccessTokens
                or verifier._issuer != issuer
                or verifier._tenant != tenant
                or verifier._audience != audience
            ):
                raise ValueError("Mismatched token issuer configuration")
        for external, local in self._bindings.items():
            if (
                type(external) is not tuple
                or len(external) != 3
                or type(external[0]) is not str
                or external[0] not in self._issuers
                or type(local) is not tuple
                or len(local) != 2
                or not all(map(is_identifier, external[1:] + local))
            ):
                raise ValueError("Invalid federated principal binding")

    def replace_keys(self, keys: Mapping[str, RSAPublicKey]) -> None:
        """Raise ValueError because pins must be rotated on a specific issuer."""
        raise ValueError("Replace keys on the individual issuer verifier")

    def verify(self, token: str, peer_der: bytes) -> Identity:
        """Authenticate against one pinned issuer or raise a generic ValueError."""
        try:
            # Bound and strictly parse routing hints. They can only reject or
            # select a verifier. Resolve local names from verified claims below.
            _header(token)
            claims = _object(base64.urlsafe_b64decode(token.split(".")[1] + "==="))
            issuer, subject, client = claims["iss"], claims["sub"], claims["client_id"]
            if (
                not isinstance(issuer, str)
                or (issuer, subject, client) not in self._bindings
            ):
                raise ValueError
            identity = self._issuers[issuer].verify(token, peer_der)
            local = self._bindings[issuer, identity.subject, identity.client_id]
            return replace(identity, subject=local[0], client_id=local[1])
        except (ValueError, KeyError, TypeError, RecursionError):
            raise ValueError("invalid access token") from None
