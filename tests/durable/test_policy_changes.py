"""Restricted operators on disposable, dedicated tenant databases."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import asdict, replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.security._authority import PolicyAuthority
from maple.security._managed_policy import Grant, Rule
from maple.security._policy_changes import PolicyChanges

pytestmark = [
    pytest.mark.durable,
    pytest.mark.skipif(
        os.getenv("MAPLE_TEST_POSTGRES") != "1", reason="needs disposable PostgreSQL"
    ),
]
_GRANTS = (Grant("actor", "client", "reader", "ops", "internal", 2100000000),)
_RULES = (Rule("reader", "GET", ("v1", "jobs"), "jobs:read", "ops", "internal"),)


@pytest.fixture
def db() -> Database:
    admin = Database.from_env()
    name = "review_" + uuid4().hex
    with closing(admin.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    owner = replace(admin, database=name)
    authority = PolicyAuthority(owner, tenant="lab")
    authority.install(retention_seconds=60)
    authority.publish(expected_version=0, grants=(), rules=())
    PolicyChanges(owner, tenant="lab").install()
    return owner


def _login(db: Database, *, reviewer: bool) -> Database:
    name = "operator_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{name}" LOGIN')
    PolicyChanges(db, tenant="lab").assign(name, reviewer=reviewer)
    return replace(db, user=name)


def _draft(db: Database) -> str:
    return PolicyChanges(db, tenant="lab").propose(
        expected_version=1, grants=_GRANTS, rules=_RULES
    )


def test_restricted_logins_and_self_review(db: Database) -> None:
    owner = PolicyChanges(db, tenant="lab")
    with pytest.raises(ValueError):
        owner.assign('bad";', reviewer=True)
    with pytest.raises(DurableError):
        owner.assign(db.user, reviewer=False)
    author = _login(db, reviewer=False)
    reviewer = _login(db, reviewer=True)
    change = _draft(author)
    with pytest.raises(DurableError):
        _draft(reviewer)
    with pytest.raises(DurableError):
        PolicyChanges(author, tenant="lab").decide(change, approve=True)
    with pytest.raises(DurableError):
        PolicyChanges(reviewer, tenant="other").decide(change, approve=True)
    for operator in (author, reviewer):
        with pytest.raises(DurableError):
            PolicyChanges(operator, tenant="lab").maintain()
        with pytest.raises(DurableError):
            PolicyChanges(operator, tenant="lab").assign(author.user, reviewer=True)
        with pytest.raises(DurableError):
            PolicyAuthority(operator, tenant="lab").publish(
                expected_version=1, grants=_GRANTS, rules=()
            )
        with pytest.raises(DurableError), operator._transaction() as cur:
            cur.execute("UPDATE maple_policy.changes SET grants='[]'")
    owner.assign(author.user, reviewer=True)
    with pytest.raises(DurableError), author._transaction() as cur:
        cur.execute("SELECT maple_policy.decide('lab',%s,true)", (change,))
    assert owner.current() == (1, (), ())


def test_exact_publication_rejection_and_replay(db: Database) -> None:
    author = _login(db, reviewer=False)
    reviewer = PolicyChanges(_login(db, reviewer=True), tenant="lab")
    rejected = _draft(author)
    change = _draft(author)
    assert rejected != change
    reviewer.decide(rejected, approve=False)
    assert reviewer.inspect(rejected)[-1] == "rejected"
    with pytest.raises(DurableError):
        reviewer.decide(rejected, approve=True)
    assert reviewer.current() == (1, (), ())
    assert reviewer.inspect(change) == (author.user, 1, _GRANTS, _RULES, "pending")
    reviewer.decide(change, approve=True)
    assert PolicyChanges(author, tenant="lab").inspect(change)[-1] == "approved"
    with pytest.raises(DurableError):
        reviewer.decide(change, approve=False)
    with pytest.raises(DurableError):
        _draft(author)
    assert PolicyAuthority(db, tenant="lab").current() == (2, _GRANTS, _RULES)


def test_expiry_and_cleanup(db: Database) -> None:
    change = _draft(_login(db, reviewer=False))
    reviewer = PolicyChanges(_login(db, reviewer=True), tenant="lab")
    with db._transaction() as cur:
        cur.execute("UPDATE maple_policy.changes SET expires=clock_timestamp()")
    with pytest.raises(DurableError):
        reviewer.inspect(change)
    with pytest.raises(DurableError):
        reviewer.decide(change, approve=True)
    assert reviewer.current() == (1, (), ())
    assert PolicyChanges(db, tenant="other").maintain() == 0
    assert PolicyChanges(db, tenant="lab").maintain() == 1


def test_concurrent_approval_rejects_stale_base(db: Database) -> None:
    author = _login(db, reviewer=False)
    reviewer = PolicyChanges(_login(db, reviewer=True), tenant="lab")
    start = Barrier(2, timeout=5)

    def publish(change: str) -> str:
        start.wait()
        try:
            reviewer.decide(change, approve=True)
        except DurableError as exc:
            return exc.code
        return "approved"

    drafts = [_draft(author), _draft(author)]
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(publish, drafts)) == ["POLICY_CONFLICT", "approved"]
    assert sorted(reviewer.inspect(c)[-1] for c in drafts) == ["approved", "pending"]
    assert reviewer.current() == (2, _GRANTS, _RULES)


def test_sql_rejects_invalid_drafts_without_changing_policy(db: Database) -> None:
    author = _login(db, reviewer=False)
    grant = asdict(_GRANTS[0])
    rule = asdict(_RULES[0])
    malformed = [
        ([{}], []),
        ([grant, grant], []),
        ([], [rule, rule]),
        ([dict(grant, expires_at=True)], []),
        ([dict(grant, expires_at=1.5)], []),
        ([dict(grant, subject=42)], []),
        ([dict(grant, purpose="")], []),
        ([dict(grant, extra=True)], []),
        ([dict(grant, clearance="unknown")], []),
        ([], [dict(rule, path=[])]),
        ([], [dict(rule, path=[None])]),
        ([], [dict(rule, method="*")]),
        ([], [dict(rule, scope="jobs:*")]),
        ([], [rule, dict(rule, classification="public")]),
    ]
    for grants, rules in malformed:
        with pytest.raises(
            DurableError, match="INVALID_POLICY"
        ), author._transaction() as cur:
            cur.execute(
                "SELECT maple_policy.propose('lab',1,%s,%s)",
                (json.dumps(grants), json.dumps(rules)),
            )
    with db._transaction() as cur:
        cur.execute("SELECT count(*) FROM maple_policy.changes")
        assert cur.fetchone()[0] == 0
    assert PolicyChanges(author, tenant="lab").current() == (1, (), ())


def test_sql_checks_session_even_with_inherited_permissions(db: Database) -> None:
    author = _login(db, reviewer=False)
    reviewer = _login(db, reviewer=True)
    other = _login(db, reviewer=False)
    change = _draft(other)
    with db._transaction() as cur:
        cur.execute(f'GRANT "{reviewer.user}" TO "{author.user}"')
    with pytest.raises(DurableError, match="FORBIDDEN"), author._transaction() as cur:
        cur.execute(f'SET ROLE "{reviewer.user}"')
        cur.execute("SELECT maple_policy.decide('lab',%s,true)", (change,))
    assert PolicyChanges(reviewer, tenant="lab").inspect(change)[-1] == "pending"
    assert PolicyChanges(other, tenant="lab").current() == (1, (), ())


def test_reject_unsafe_assignment_and_inputs(db: Database) -> None:
    owner = PolicyChanges(db, tenant="lab")
    login = "writer_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{login}" LOGIN')
        cur.execute(f'GRANT UPDATE(rules) ON maple_policy.changes TO "{login}"')
    with pytest.raises(DurableError, match="INVALID_GRANT"):
        owner.assign(login, reviewer=False)
    with pytest.raises(ValueError):
        owner.install(retention_seconds=0)
    with pytest.raises(ValueError):
        owner.propose(expected_version=0, grants=(), rules=())
    with pytest.raises(DurableError):
        PolicyChanges(db, tenant="other").assign(login, reviewer=True)


def test_runtime_login_cannot_operate_after_assignment(db: Database) -> None:
    author = _login(db, reviewer=False)
    reviewer = _login(db, reviewer=True)
    change = _draft(author)
    authority = PolicyAuthority(db, tenant="lab")
    authority.grant_runtime(author.user)
    authority.grant_runtime(reviewer.user)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _draft(author)
    with pytest.raises(DurableError, match="FORBIDDEN"):
        PolicyChanges(reviewer, tenant="lab").decide(change, approve=True)
    with pytest.raises(DurableError):
        PolicyChanges(author, tenant="lab").inspect(change)
    assert authority.current() == (1, (), ())
