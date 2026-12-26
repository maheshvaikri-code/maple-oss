"""Admission checks for the enterprise RunServer."""

from __future__ import annotations

from dataclasses import replace
from unittest.mock import Mock, call, patch

import pytest

from maple.security.access_policy import AccessPolicy, Permission, Review
from maple.security.access_token import Identity

_DECIDE = ("v1", "approvals", "a1", "decide")
_SCOPE = "approval:decide"
_ID = Identity("tenant", "r", "client", "t1", (_SCOPE,), 200)
_ASSIGNMENT = Review("sender", "worker", "r")


@pytest.fixture
def host(monkeypatch: pytest.MonkeyPatch) -> Mock:
    monkeypatch.setattr("maple.security.access_policy.time", lambda: 100)
    callbacks = Mock()
    callbacks.allowed.return_value = True
    callbacks.review.return_value = _ASSIGNMENT
    callbacks.audit.return_value = True
    return callbacks


@pytest.fixture
def policy(host: Mock) -> AccessPolicy:
    return AccessPolicy(allowed=host.allowed, review=host.review, audit=host.audit)


@pytest.mark.parametrize(
    "scopes",
    [
        (),
        ("*",),
        ("approval:*",),
        (_SCOPE, "*"),
        ("approval:decide:extra",),
        ("Approval:decide",),
    ],
)
def test_requires_exact_scope(
    policy: AccessPolicy, host: Mock, scopes: tuple[str, ...]
) -> None:
    identity = replace(_ID, scopes=scopes)
    assert not policy.authorize(identity, "POST", _DECIDE, _SCOPE, record=True)
    assert host.mock_calls == []


@pytest.mark.parametrize(
    "assignment",
    [
        None,
        True,
        Review("r", "worker", "r"),
        Review("sender", "r", "r"),
        Review("sender", "worker", "other"),
        Review("", "worker", "r"),
        Review("sender", " ", "r"),
        Review("r ", "worker", "r"),
        Review("sender", "*", "r"),
        Review("x" * 129, "worker", "r"),
    ],
)
def test_requires_independent_reviewer(
    policy: AccessPolicy, host: Mock, assignment: object
) -> None:
    host.review.return_value = assignment
    assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
    host.audit.assert_not_called()


@pytest.mark.parametrize("action", ["respond", "reject", "continue"])
def test_human_review_rechecked_at_admission(
    policy: AccessPolicy, host: Mock, action: str
) -> None:
    path = ("v1", "interactions", "i1", action)
    scope = "interaction:write"
    identity = replace(_ID, scopes=(scope,))
    assert policy.authorize(identity, "POST", path, scope, record=False)
    host.audit.assert_not_called()
    host.review.return_value = None
    assert not policy.authorize(identity, "POST", path, scope, record=True)
    host.audit.assert_not_called()
    host.review.return_value = _ASSIGNMENT
    assert policy.authorize(identity, "POST", path, scope, record=True)
    host.audit.assert_called_once_with(
        Permission("tenant", "r", "client", "POST", path, scope)
    )


def test_permission_loss_after_preflight(policy: AccessPolicy, host: Mock) -> None:
    expected = Permission("tenant", "r", "client", "POST", _DECIDE, _SCOPE)
    assert policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=False)
    host.allowed.return_value = False
    assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
    assert host.mock_calls == [
        call.allowed(expected),
        call.review(expected),
        call.allowed(expected),
    ]


@pytest.mark.parametrize("provider", ["allowed", "review", "audit"])
def test_provider_failure_denies(
    policy: AccessPolicy, host: Mock, provider: str
) -> None:
    callback = getattr(host, provider)
    callback.return_value = 1
    assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
    callback.side_effect = TimeoutError
    assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)


def test_expiry_before_and_during_admission(policy: AccessPolicy, host: Mock) -> None:
    with patch("maple.security.access_policy.time", return_value=200):
        assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
    assert host.mock_calls == []
    with patch("maple.security.access_policy.time", return_value=199) as clock:

        def acknowledge(permission: Permission) -> bool:
            clock.return_value = 200
            return True

        host.audit.side_effect = acknowledge
        assert not policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
        host.audit.assert_called_once()


@pytest.mark.parametrize(
    "path",
    [
        ("v1", "approvals", "a1", "consume"),
        ("v1", "approvals", "", "decide"),
        ("v1", "approvals", "*", "decide"),
        ("v1", "interactions", "i1", "unknown"),
        ("v1", "interactions", "notifications", "extra"),
        _DECIDE + ("extra",),
    ],
)
def test_unknown_review_mutations_denied(
    policy: AccessPolicy, host: Mock, path: tuple[str, ...]
) -> None:
    assert not policy.authorize(_ID, "POST", path, _SCOPE, record=True)
    host.audit.assert_not_called()


@pytest.mark.parametrize(
    "method,path,scope",
    [
        ("GET", ("v1", "approvals", "a1"), "approval:read"),
        ("GET", ("v1", "interactions", "pending", "1"), "interaction:read"),
        ("POST", ("v1", "approvals", "notifications"), "approval:notify"),
        ("POST", ("v1", "interactions", "notifications"), "interaction:notify"),
        ("POST", ("v1", "interactions", "i1", "consume"), "interaction:consume"),
        ("GET", ("healthz",), "health:read"),
    ],
)
def test_non_review_admission(
    policy: AccessPolicy, host: Mock, method: str, path: tuple[str, ...], scope: str
) -> None:
    identity = replace(_ID, scopes=(scope,))
    assert policy.authorize(identity, method, path, scope, record=True)
    permission = Permission("tenant", "r", "client", method, path, scope)
    assert host.mock_calls == [call.allowed(permission), call.audit(permission)]


def test_permission_is_bound_to_identity_and_resource(host: Mock) -> None:
    grants = {Permission("tenant", "r", "client", "POST", _DECIDE, _SCOPE)}
    policy = AccessPolicy(
        allowed=grants.__contains__, review=host.review, audit=host.audit
    )
    for identity in (
        replace(_ID, tenant="other"),
        replace(_ID, subject="other"),
        replace(_ID, client_id="other"),
    ):
        assert not policy.authorize(identity, "POST", _DECIDE, _SCOPE, record=True)
    other = ("v1", "approvals", "a2", "decide")
    assert not policy.authorize(_ID, "POST", other, _SCOPE, record=True)
    assert host.mock_calls == []
    assert policy.authorize(_ID, "POST", _DECIDE, _SCOPE, record=True)
    host.audit.assert_called_once_with(next(iter(grants)))


@pytest.mark.parametrize("provider", ["allowed", "review", "audit"])
def test_invalid_callback_rejected(provider: str) -> None:
    callbacks = Mock()
    setattr(callbacks, provider, None)
    with pytest.raises(ValueError):
        AccessPolicy(
            allowed=callbacks.allowed, review=callbacks.review, audit=callbacks.audit
        )
