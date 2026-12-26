# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Host-backed admission for authenticated enterprise RunServer requests."""

from __future__ import annotations

from dataclasses import dataclass
from time import time
from typing import Callable

from .access_token import Identity, is_identifier

__all__ = ["AccessPolicy", "Permission", "Review"]


@dataclass(frozen=True)
class Permission:
    """Exact resource and operation presented to the tenant's host callbacks."""

    tenant: str
    subject: str
    client_id: str
    method: str
    path: tuple[str, ...]
    scope: str


@dataclass(frozen=True)
class Review:
    """Current ownership and assignment in the host's canonical actor namespace."""

    submitter: str
    executor: str
    reviewer: str


class AccessPolicy:
    """Check live permissions and independent review before recording admission.

    The host supplies trusted, synchronous callbacks with bounded execution time.
    The review callback must use authoritative ownership for the exact resource.
    """

    def __init__(
        self,
        *,
        allowed: Callable[[Permission], bool],
        review: Callable[[Permission], Review | None],
        audit: Callable[[Permission], bool],
    ) -> None:
        if not all(callable(callback) for callback in (allowed, review, audit)):
            raise ValueError(
                "Access policy requires permission, review and audit callbacks"
            )
        self._allowed = allowed
        self._review = review
        self._audit = audit

    def authorize(
        self,
        identity: Identity,
        method: str,
        path: tuple[str, ...],
        scope: str,
        *,
        record: bool,
    ) -> bool:
        """Check a verified identity against a server-selected route and scope.

        Use record=False only for preflight. Repeat with record=True immediately
        before dispatch so an audit acknowledgement is required for admission.
        """
        if (
            type(record) is not bool
            or method not in ("GET", "POST")
            or not isinstance(path, tuple)
            or not path
            or any(not part or "*" in part for part in path)
            or not scope
            or not isinstance(identity.scopes, tuple)
            or scope not in identity.scopes
            or any("*" in grant for grant in identity.scopes)
            or not time() < identity.expires_at
        ):
            return False

        permission = Permission(
            identity.tenant, identity.subject, identity.client_id, method, path, scope
        )
        try:
            if self._allowed(permission) is not True or not self._review_ok(permission):
                return False
            if record and self._audit(permission) is not True:
                return False
        except Exception:
            # Provider faults are denials. Never echo provider details to clients.
            return False
        return time() < identity.expires_at

    def _review_ok(self, permission: Permission) -> bool:
        path = permission.path
        if path[:2] not in (("v1", "approvals"), ("v1", "interactions")):
            return True
        if permission.method == "GET":
            return len(path) == 3 or (len(path) == 4 and path[2] == "pending")
        if path[2:] == ("notifications",):
            return True
        if len(path) != 4:
            return False
        if path[1] == "approvals":
            if path[3] != "decide":
                return False
        elif path[3] == "consume":
            return True
        elif path[3] not in ("respond", "reject", "continue"):
            return False

        assignment = self._review(permission)
        return (
            isinstance(assignment, Review)
            and is_identifier(assignment.submitter)
            and is_identifier(assignment.executor)
            and is_identifier(assignment.reviewer)
            and permission.subject == assignment.reviewer
            and permission.subject not in (assignment.submitter, assignment.executor)
        )
