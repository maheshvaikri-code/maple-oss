"""Distributed admission using a synthetic authority and real local evidence."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path
from unittest.mock import Mock, call

import pytest

from maple.security._distributed_policy import DistributedPolicy, simulate
from maple.security._governance_journal import AuditJournal
from maple.security._managed_policy import Grant, Rule
from maple.security.access_policy import Review
from maple.security.access_token import Identity

_PATH = ("v1", "approvals", "a1", "decide")
_SCOPE = "approval:decide"
_ACTOR = Identity("acme", "r", "cli", "token", (_SCOPE,), 300)
_GRANT = Grant("r", "cli", "lead", "triage", "restricted", 200)
_RULE = Rule("lead", "POST", _PATH, _SCOPE, "triage", "confidential")
_ASSIGNMENT = Review("author", "executor", "r")


@pytest.fixture(autouse=True)
def clock(monkeypatch: pytest.MonkeyPatch) -> Mock:
    now = Mock(return_value=100)
    monkeypatch.setattr("maple.security.access_policy.time", now)
    monkeypatch.setattr("maple.security._managed_policy.time", now)
    monkeypatch.setattr("maple.security._distributed_policy.time", now)
    return now


@pytest.fixture
def authority() -> Mock:
    source = Mock(tenant="acme")
    source.current.return_value = (1, (_GRANT,), (_RULE,))
    source.acknowledge.return_value = True
    return source


@pytest.fixture
def journal(tmp_path: Path) -> AuditJournal:
    return AuditJournal(
        tmp_path / "events.db", tenant="acme", key=b"x" * 32, retention_seconds=600
    )


@pytest.fixture
def review() -> Mock:
    return Mock(return_value=_ASSIGNMENT)


@pytest.fixture
def policy(authority: Mock, journal: AuditJournal, review: Mock) -> DistributedPolicy:
    return DistributedPolicy(
        authority=authority, node="n1", journal=journal, review=review
    )


def test_each_check_pulls_and_only_decisions_record(
    policy: DistributedPolicy, authority: Mock, journal: AuditJournal
) -> None:
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=False)
    authority.acknowledge.assert_not_called()
    assert not journal.snapshot()
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    authority.current.return_value = (2, (), (_RULE,))
    for record in (False, True):
        assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=record)
    assert authority.current.call_count == 4
    assert authority.acknowledge.call_args_list == [
        call(version=1, node="n1", allowed=True),
        call(version=2, node="n1", allowed=False),
        call(version=2, node="n1", allowed=False),
    ]
    assert [r.outcome for r in journal.snapshot()] == ["allowed", "denied", "denied"]


def test_foreign_tenant_rejected_before_io(
    policy: DistributedPolicy, authority: Mock, journal: AuditJournal, review: Mock
) -> None:
    assert not policy.authorize(
        replace(_ACTOR, tenant="other"), "POST", _PATH, _SCOPE, record=True
    )
    assert not authority.mock_calls and not review.mock_calls and not journal.snapshot()
    authority.tenant = "other"
    with pytest.raises(ValueError):
        DistributedPolicy(
            authority=authority, node="n1", journal=journal, review=review
        )


def test_no_cache_on_failure(policy: DistributedPolicy, authority: Mock) -> None:
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=False)
    authority.current.side_effect = ConnectionError()
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    authority.acknowledge.assert_not_called()


@pytest.mark.parametrize("result", [False, 1, TimeoutError()])
def test_stale_or_failed_acknowledgement(
    policy: DistributedPolicy, authority: Mock, result: object
) -> None:
    authority.acknowledge.side_effect = [result]
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    authority.acknowledge.assert_called_once_with(version=1, node="n1", allowed=True)


@pytest.mark.parametrize("expiry", [150, 200])
def test_expiry_during_acknowledgement(
    policy: DistributedPolicy, authority: Mock, clock: Mock, expiry: int
) -> None:
    def delay(**kwargs: object) -> bool:
        clock.return_value = expiry
        return True

    authority.acknowledge.side_effect = delay
    actor = replace(_ACTOR, expires_at=150) if expiry == 150 else _ACTOR
    assert not policy.authorize(actor, "POST", _PATH, _SCOPE, record=True)
    authority.acknowledge.assert_called_once_with(version=1, node="n1", allowed=True)


def test_missing_evidence_denies(
    policy: DistributedPolicy,
    authority: Mock,
    journal: AuditJournal,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(journal, "record", Mock(side_effect=OSError()))
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    authority.acknowledge.assert_called_once_with(version=1, node="n1", allowed=False)


@pytest.mark.parametrize(
    "grant,assignment,expected",
    [
        (_GRANT, _ASSIGNMENT, True),
        (_GRANT, None, False),
        (_GRANT, replace(_ASSIGNMENT, submitter="r"), False),
        (_GRANT, replace(_ASSIGNMENT, executor="r"), False),
        (replace(_GRANT, clearance="public"), _ASSIGNMENT, False),
        (replace(_GRANT, expires_at=100), _ASSIGNMENT, False),
    ],
)
def test_simulation_matches_live_without_side_effects(
    policy: DistributedPolicy,
    authority: Mock,
    review: Mock,
    journal: AuditJournal,
    grant: Grant,
    assignment: Review | None,
    expected: bool,
) -> None:
    assert (
        simulate(
            _ACTOR,
            "POST",
            _PATH,
            _SCOPE,
            tenant="acme",
            grants=(grant,),
            rules=(_RULE,),
            assignment=assignment,
        )
        is expected
    )
    assert not authority.mock_calls and not review.mock_calls and not journal.snapshot()
    authority.current.return_value = (1, (grant,), (_RULE,))
    review.return_value = assignment
    assert policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True) is expected


def test_invalid_snapshot_denied_before_evidence(
    authority: Mock, policy: DistributedPolicy, journal: AuditJournal
) -> None:
    authority.current.return_value = (0, (_GRANT,), (_RULE,))
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=True)
    authority.acknowledge.assert_not_called()
    assert not journal.snapshot()


def test_foreign_simulation_cannot_use_local_grant() -> None:
    assert not simulate(
        _ACTOR,
        "POST",
        _PATH,
        _SCOPE,
        tenant="other",
        grants=(_GRANT,),
        rules=(_RULE,),
        assignment=_ASSIGNMENT,
    )


def test_review_failure_recorded_as_preflight_denial(
    policy: DistributedPolicy, authority: Mock, journal: AuditJournal, review: Mock
) -> None:
    review.side_effect = TimeoutError()
    assert not policy.authorize(_ACTOR, "POST", _PATH, _SCOPE, record=False)
    authority.acknowledge.assert_called_once_with(version=1, node="n1", allowed=False)
    assert [r.outcome for r in journal.snapshot()] == ["denied"]
