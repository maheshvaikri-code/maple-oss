# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Tenant-local managed admission for the enterprise listener."""

from __future__ import annotations

from dataclasses import dataclass
from threading import Lock
from time import time
from typing import Callable

from ._governance_journal import AuditJournal
from .access_policy import AccessPolicy, Permission, Review
from .access_token import _SCOPE, Identity, is_identifier

_LEVELS = ("public", "internal", "confidential", "restricted")


@dataclass(frozen=True)
class Grant:
    """Host assignment for one actor, client and purpose until Unix expiry."""

    subject: str
    client_id: str
    role: str
    purpose: str
    clearance: str
    expires_at: int


@dataclass(frozen=True)
class Rule:
    """One exact server operation available to a role for a given purpose."""

    role: str
    method: str
    path: tuple[str, ...]
    scope: str
    purpose: str
    classification: str


def _validate(version: int, grants: tuple[Grant, ...], rules: tuple[Rule, ...]) -> None:
    if type(version) is not int or not 0 < version < 2**63:
        raise ValueError("Expected a positive journal-compatible version")
    if type(grants) is not tuple or type(rules) is not tuple:
        raise ValueError("Grants and rules must be tuples")
    for grant in grants:
        if (
            type(grant) is not Grant
            or not all(
                is_identifier(field)
                for field in (grant.subject, grant.client_id, grant.role, grant.purpose)
            )
            or type(grant.clearance) is not str
            or grant.clearance not in _LEVELS
            or type(grant.expires_at) is not int
            or grant.expires_at <= 0
        ):
            raise ValueError("Invalid managed grant")
    labels: dict[tuple[str, tuple[str, ...]], str] = {}
    for rule in rules:
        if (
            type(rule) is not Rule
            or not is_identifier(rule.role)
            or not is_identifier(rule.purpose)
            or type(rule.method) is not str
            or rule.method not in ("GET", "POST")
            or type(rule.path) is not tuple
            or not rule.path
            or not all(map(is_identifier, rule.path))
            or type(rule.scope) is not str
            or not _SCOPE.fullmatch(rule.scope)
            or type(rule.classification) is not str
            or rule.classification not in _LEVELS
        ):
            raise ValueError("Invalid managed rule")
        if (
            labels.setdefault((rule.method, rule.path), rule.classification)
            != rule.classification
        ):
            raise ValueError("Conflicting classifications for one operation")


class ManagedPolicy(AccessPolicy):
    """Thread-safe, single-tenant policy. Host review must be bounded and live.

    Snapshot changes invalidate outstanding checks. No host callback or journal
    I/O holds the snapshot lock. Versions are monotonic within this instance.
    """

    def __init__(
        self,
        *,
        tenant: str,
        version: int,
        grants: tuple[Grant, ...],
        rules: tuple[Rule, ...],
        review: Callable[[Permission], Review | None],
        journal: AuditJournal,
    ) -> None:
        if (
            not is_identifier(tenant)
            or not isinstance(journal, AuditJournal)
            or tenant != journal.tenant
        ):
            raise ValueError("Expected a journal for the policy tenant")
        if not callable(review):
            raise ValueError("Expected a review callback")
        _validate(version, grants, rules)
        self._tenant = tenant
        self._journal = journal
        self._review = review
        self._lock = Lock()
        self._snapshot = (version, grants, rules)

    def replace(
        self, *, version: int, grants: tuple[Grant, ...], rules: tuple[Rule, ...]
    ) -> None:
        """Atomically install a newer validated configuration, including revocations."""
        _validate(version, grants, rules)
        with self._lock:
            if version <= self._snapshot[0]:
                raise ValueError("Policy version must increase")
            self._snapshot = (version, grants, rules)

    def _current(self, version: int, expiry: int) -> bool:
        with self._lock:
            return expiry > 0 and version == self._snapshot[0] and time() < expiry

    def authorize(
        self,
        identity: Identity,
        method: str,
        path: tuple[str, ...],
        scope: str,
        *,
        record: bool,
    ) -> bool:
        """Check verified claims afresh. Require recorded admission before dispatch."""
        return self._authorize_until(identity, method, path, scope, record=record) > 0

    def _authorize_until(
        self,
        identity: Identity,
        method: str,
        path: tuple[str, ...],
        scope: str,
        *,
        record: bool,
    ) -> int:
        """Return the admission deadline, or zero on denial."""
        if identity.tenant != self._tenant or type(record) is not bool:
            return 0
        with self._lock:
            version, grants, rules = self._snapshot

        decision = _evaluate(
            identity,
            method,
            path,
            scope,
            grants,
            rules,
            self._review,
            lambda expiry: self._current(version, expiry),
        )
        allowed = decision.allowed
        expiry = decision.expiry
        if allowed and not record:
            return expiry
        try:
            acknowledged = self._journal.record(
                decision.permission,
                version=version,
                outcome="allowed" if allowed else "denied",
                classification=decision.classification,
                reviewed=decision.reviewed,
            )
        except Exception:
            # Provider faults must never leak through the listener.
            return 0
        return (
            expiry
            if allowed and acknowledged is True and self._current(version, expiry)
            else 0
        )


@dataclass(frozen=True)
class _Decision:
    permission: Permission
    classification: str
    reviewed: bool
    allowed: bool
    expiry: int


def _evaluate(
    identity: Identity,
    method: str,
    path: tuple[str, ...],
    scope: str,
    grants: tuple[Grant, ...],
    rules: tuple[Rule, ...],
    reviewer: Callable[[Permission], Review | None],
    current: Callable[[int], bool],
) -> _Decision:
    permission = Permission(
        identity.tenant, identity.subject, identity.client_id, method, path, scope
    )
    classification = "unknown"
    roles = set()
    for rule in rules:
        if rule.method == method and rule.path == path:
            classification = rule.classification
            if rule.scope == scope:
                roles.add((rule.role, rule.purpose))
    expiry = max(
        (
            grant.expires_at
            for grant in grants
            if grant.subject == identity.subject
            and grant.client_id == identity.client_id
            and (grant.role, grant.purpose) in roles
            and _LEVELS.index(grant.clearance) >= _LEVELS.index(classification)
        ),
        default=0,
    )
    expiry = min(expiry, identity.expires_at)
    requested = False

    def review(request: Permission) -> Review | None:
        nonlocal requested
        requested = True
        return reviewer(request)

    # A per-call wrapper tracks whether the base policy required an assignment,
    # without duplicating its review routes or sharing state across callers.
    check = AccessPolicy(
        allowed=lambda _: current(expiry),
        review=review,
        audit=lambda _: False,
    )
    passed = check.authorize(identity, method, path, scope, record=False)
    allowed = passed and current(expiry)
    return _Decision(permission, classification, requested and passed, allowed, expiry)
