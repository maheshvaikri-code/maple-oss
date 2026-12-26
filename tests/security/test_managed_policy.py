"""Managed admission against synthetic identities and an isolated journal."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock

import pytest

from maple.security._governance_journal import AuditJournal
from maple.security._managed_policy import Grant, ManagedPolicy, Rule
from maple.security.access_policy import Permission, Review
from maple.security.access_token import Identity

_PATH = ("v1", "approvals", "a1", "decide")
_SCOPE = "approval:decide"
_ACTOR = Identity("acme", "r", "cli", "token", (_SCOPE,), 300)
_GRANT = Grant("r", "cli", "lead", "triage", "restricted", 200)
_RULE = Rule("lead", "POST", _PATH, _SCOPE, "triage", "confidential")
_ASSIGNMENT = Review("author", "executor", "r")


@pytest.fixture
def journal(tmp_path: Path) -> AuditJournal:
    return AuditJournal(
        tmp_path / "events.db", tenant="acme", key=b"x" * 32, retention_seconds=600
    )


@pytest.fixture
def review() -> Mock:
    return Mock(return_value=_ASSIGNMENT)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> Mock:
    now = Mock(return_value=100)
    monkeypatch.setattr("maple.security.access_policy.time", now)
    monkeypatch.setattr("maple.security._managed_policy.time", now)
    return now


@pytest.fixture
def policy(journal: AuditJournal, review: Mock, clock: Mock) -> ManagedPolicy:
    return ManagedPolicy(
        tenant="acme",
        version=1,
        grants=(_GRANT,),
        rules=(_RULE,),
        review=review,
        journal=journal,
    )


def test_exact_identity_route_and_scope(
    policy: ManagedPolicy, journal: AuditJournal, review: Mock
) -> None:
    assert not policy.authorize(
        replace(_ACTOR, tenant="other"), "POST", _PATH, _SCOPE, record=True
    )
    assert not journal.snapshot()
    for actor in (
        replace(_ACTOR, subject="other"),
        replace(_ACTOR, client_id="other"),
        replace(_ACTOR, scopes=(_SCOPE, "*")),
        replace(_ACTOR, scopes=("approval:read",)),
        replace(_ACTOR, expires_at=100),
    ):
        assert not policy.authorize(actor, "POST", _PATH, _SCOPE, record=False)
    assert not policy.authorize(_ACTOR, "GET", _PATH, _SCOPE, record=True)
    assert not policy.authorize(
        _ACTOR, "POST", ("v1", "approvals", "a2", "decide"), _SCOPE, record=True
    )
    assert not policy.authorize(
        replace(_ACTOR, scopes=("approval:read",)),
        "POST",
        _PATH,
        "approval:read",
        record=True,
    )
    review.assert_not_called()
    rows = journal.snapshot()
    assert len(rows) == 8
    assert all(row.outcome == "denied" and not row.reviewed for row in rows)
    assert rows[0].classification == "confidential"
    assert rows[-2].classification == "unknown"


def test_one_grant_must_satisfy_every_condition(
    policy: ManagedPolicy, review: Mock
) -> None:
    grants = (
        replace(_GRANT, role="staff"),
        replace(_GRANT, purpose="other"),
        replace(_GRANT, clearance="internal"),
        replace(_GRANT, expires_at=100),
    )
    policy.replace(version=2, grants=grants, rules=(_RULE,))
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    review.assert_not_called()


def test_replacement_is_monotonic_and_atomic(
    policy: ManagedPolicy, journal: AuditJournal
) -> None:
    with pytest.raises(ValueError):
        policy.replace(
            version=2,
            grants=(),
            rules=(_RULE, replace(_RULE, classification="public", role="staff")),
        )
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=False)
    assert not journal.snapshot()
    policy.replace(version=2, grants=(), rules=())
    for version in (1, 2, True, 0):
        with pytest.raises(ValueError):
            policy.replace(version=version, grants=(_GRANT,), rules=(_RULE,))
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    (row,) = journal.snapshot()
    assert (row.outcome, row.version) == ("denied", 2)


@pytest.mark.parametrize(
    "assignment",
    [
        None,
        Review("r", "executor", "r"),
        Review("author", "r", "r"),
        Review("author", "executor", "other"),
        TimeoutError("private"),
    ],
)
def test_independent_assignment_rechecked(
    policy: ManagedPolicy, journal: AuditJournal, review: Mock, assignment: object
) -> None:
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=False)
    review.side_effect = [assignment]
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    (row,) = journal.snapshot()
    assert (row.reviewed, row.outcome) == (False, "denied")


def test_review_flag_only_for_verified_assignment(
    policy: ManagedPolicy, journal: AuditJournal, review: Mock
) -> None:
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    read = replace(
        _RULE,
        method="GET",
        path=_PATH[:-1],
        scope="approval:read",
        classification="restricted",
    )
    policy.replace(version=3, grants=(_GRANT,), rules=(read,))
    assert policy.authorize(
        replace(_ACTOR, scopes=(read.scope,)),
        read.method,
        read.path,
        read.scope,
        record=True,
    )
    review.assert_called_once_with(
        Permission("acme", "r", "cli", "POST", _PATH, _SCOPE)
    )
    assert [(row.version, row.reviewed, row.outcome) for row in journal.snapshot()] == [
        (1, True, "allowed"),
        (3, False, "allowed"),
    ]


@pytest.mark.parametrize("expire", [True, False])
def test_change_during_review_denies(
    policy: ManagedPolicy,
    review: Mock,
    clock: Mock,
    expire: bool,
    journal: AuditJournal,
) -> None:
    def change(permission: Permission) -> Review:
        if expire:
            clock.return_value = 200
        else:
            policy.replace(version=2, grants=(), rules=())
        return _ASSIGNMENT

    review.side_effect = change
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    assert journal.snapshot()[0].outcome == "denied"


def test_rejects_invalid_configuration(journal: AuditJournal, review: Mock) -> None:
    with pytest.raises(ValueError):
        ManagedPolicy(
            tenant="other",
            version=1,
            grants=(),
            rules=(),
            review=review,
            journal=journal,
        )
    for grant in (
        replace(_GRANT, subject="*"),
        replace(_GRANT, clearance="unknown"),
        replace(_GRANT, expires_at=True),
    ):
        with pytest.raises(ValueError):
            ManagedPolicy(
                tenant="acme",
                version=1,
                grants=(grant,),
                rules=(),
                review=review,
                journal=journal,
            )
    for rule in (
        replace(_RULE, path=()),
        replace(_RULE, path=("v1", "*")),
        replace(_RULE, method="post"),
        replace(_RULE, scope="approval:*"),
        replace(_RULE, classification="unknown"),
    ):
        with pytest.raises(ValueError):
            ManagedPolicy(
                tenant="acme",
                version=1,
                grants=(),
                rules=(rule,),
                review=review,
                journal=journal,
            )


def test_competing_replacements_install_one_version(policy: ManagedPolicy) -> None:
    def install(index: int) -> bool:
        try:
            policy.replace(version=2, grants=(), rules=())
        except ValueError:
            return False
        return True

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sum(pool.map(install, range(8))) == 1
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)


def test_expiry_during_record_blocks_dispatch(
    policy: ManagedPolicy,
    journal: AuditJournal,
    clock: Mock,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def acknowledge(permission: Permission, **fields: object) -> bool:
        clock.return_value = 200
        return True

    monkeypatch.setattr(journal, "record", acknowledge)
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)


def test_journal_exception_denies_without_disclosing_details(
    policy: ManagedPolicy, journal: AuditJournal, monkeypatch: pytest.MonkeyPatch
) -> None:
    record = Mock(side_effect=RuntimeError("private"))
    monkeypatch.setattr(journal, "record", record)
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    record.assert_called_once()
    assert not journal.snapshot()
