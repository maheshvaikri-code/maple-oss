# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-tenant admission against a live authority and offline policy simulation."""

from __future__ import annotations

from time import time
from typing import TYPE_CHECKING, Callable

from ._governance_journal import AuditJournal
from ._managed_policy import Grant, ManagedPolicy, Rule, _evaluate, _validate
from .access_policy import AccessPolicy, Permission, Review
from .access_token import Identity, is_identifier

if TYPE_CHECKING:
    from ._authority import PolicyAuthority


class DistributedPolicy(AccessPolicy):
    """Pull a fresh snapshot per check. Concurrent callers share no snapshot.

    Supply a bounded, thread-safe review callback and an opaque node alias.
    Local evidence precedes central acknowledgement. Neither proves dispatch.
    """

    def __init__(
        self,
        *,
        authority: PolicyAuthority,
        node: str,
        journal: AuditJournal,
        review: Callable[[Permission], Review | None],
    ) -> None:
        if not is_identifier(node):
            raise ValueError("Expected an opaque node identifier")
        if (
            not isinstance(journal, AuditJournal)
            or journal.tenant != authority.tenant
            or not callable(review)
        ):
            raise ValueError("Expected a matching tenant journal and review callback")
        self._authority = authority
        self._node = node
        self._journal = journal
        self._review = review

    def authorize(
        self,
        identity: Identity,
        method: str,
        path: tuple[str, ...],
        scope: str,
        *,
        record: bool,
    ) -> bool:
        """Require current policy and both acknowledgements for final admission."""
        if identity.tenant != self._journal.tenant or type(record) is not bool:
            return False
        try:
            version, grants, rules = self._authority.current()
            policy = ManagedPolicy(
                tenant=self._authority.tenant,
                version=version,
                grants=grants,
                rules=rules,
                review=self._review,
                journal=self._journal,
            )
            expiry = policy._authorize_until(
                identity, method, path, scope, record=record
            )
            if expiry and not record:
                return True
            acknowledged = self._authority.acknowledge(
                version=version, node=self._node, allowed=expiry > 0
            )
        except Exception:
            # A provider error or malformed snapshot cannot authorize a request.
            return False
        return acknowledged is True and expiry > 0 and time() < expiry


def simulate(
    identity: Identity,
    method: str,
    path: tuple[str, ...],
    scope: str,
    *,
    tenant: str,
    grants: tuple[Grant, ...],
    rules: tuple[Rule, ...],
    assignment: Review | None = None,
) -> bool:
    """Check a proposal offline. Invalid policy configurations raise ValueError."""
    if not is_identifier(tenant) or tenant != identity.tenant:
        return False
    _validate(1, grants, rules)
    return _evaluate(
        identity,
        method,
        path,
        scope,
        grants,
        rules,
        lambda _: assignment,
        lambda expiry: 0 < expiry and time() < expiry,
    ).allowed
