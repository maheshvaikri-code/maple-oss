"""Opt-in tests against fresh databases on the disposable cluster."""

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from threading import Barrier
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError
from maple.security._authority import PolicyAuthority
from maple.security._managed_policy import Grant, Rule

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
    name = "policy_" + uuid4().hex
    with closing(admin.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    return replace(admin, database=name)


def test_binding_and_snapshot_validation(db: Database) -> None:
    with pytest.raises(ValueError):
        PolicyAuthority(db, tenant="")
    owner = PolicyAuthority(db, tenant="lab")
    with pytest.raises(ValueError):
        owner.install(retention_seconds=0)
    with pytest.raises(ValueError):
        owner.install(retention_seconds=1, capacity=True)
    owner.install(retention_seconds=60)
    with pytest.raises(DurableError):
        owner.install(retention_seconds=1)
    with pytest.raises(DurableError):
        owner.current()
    assert owner.publish(expected_version=0, grants=_GRANTS, rules=_RULES) == 1
    with pytest.raises(ValueError):
        owner.publish(expected_version=True, grants=(), rules=())
    with pytest.raises(ValueError):
        owner.publish(
            expected_version=1, grants=(), rules=(replace(_RULES[0], method="*"),)
        )
    foreign = PolicyAuthority(db, tenant="Lab")
    with pytest.raises(DurableError):
        foreign.current()
    with pytest.raises(DurableError):
        foreign.publish(expected_version=1, grants=(), rules=())
    assert not foreign.acknowledge(version=1, node="a", allowed=True)
    assert owner.current() == (1, _GRANTS, _RULES)
    assert owner.report() == {}


def test_concurrent_publish_and_capacity(db: Database) -> None:
    owner = PolicyAuthority(db, tenant="lab")
    owner.install(retention_seconds=60, capacity=1)
    start = Barrier(2, timeout=5)

    def publish() -> str:
        start.wait()
        try:
            return str(owner.publish(expected_version=0, grants=_GRANTS, rules=_RULES))
        except DurableError as exc:
            return exc.code

    def admit() -> bool:
        start.wait()
        return owner.acknowledge(version=1, node="a", allowed=True)

    with ThreadPoolExecutor(max_workers=2) as pool:
        writers = [pool.submit(publish) for _ in range(2)]
        assert sorted(f.result() for f in writers) == ["1", "POLICY_CONFLICT"]
        readers = [pool.submit(admit) for _ in range(2)]
        assert sorted(f.result() for f in readers) == [False, True]
    assert owner.report() == {"a": {"allowed": 1, "denied": 0}}
    assert owner.publish(expected_version=1, grants=(), rules=()) == 2
    assert owner.current() == (2, (), ())


def test_runtime_privileges_and_retention(db: Database) -> None:
    owner = PolicyAuthority(db, tenant="lab")
    owner.install(retention_seconds=60, capacity=2)
    owner.publish(expected_version=0, grants=_GRANTS, rules=_RULES)
    name = "runtime_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{name}" LOGIN')
    runtime = PolicyAuthority(replace(db, user=name), tenant="lab")
    with pytest.raises(DurableError):
        runtime.current()
    with pytest.raises(ValueError):
        owner.grant_runtime('a"; --')
    with pytest.raises(DurableError):
        owner.grant_runtime(db.user)
    with pytest.raises(DurableError):
        PolicyAuthority(db, tenant="other").grant_runtime(name)
    owner.grant_runtime(name)
    assert runtime.current() == (1, _GRANTS, _RULES)
    with pytest.raises(DurableError):
        runtime.publish(expected_version=1, grants=(), rules=())
    with pytest.raises(DurableError):
        runtime.report()
    with pytest.raises(DurableError):
        runtime.maintain()
    with pytest.raises(DurableError):
        runtime.grant_runtime(name)
    assert runtime.acknowledge(version=1, node="a", allowed=True)
    owner.publish(expected_version=1, grants=(), rules=())
    assert not runtime.acknowledge(version=1, node="a", allowed=True)
    assert not runtime.acknowledge(version=2, node="invalid node", allowed=True)
    assert runtime.acknowledge(version=2, node="b", allowed=False)
    assert owner.report() == {
        "a": {"allowed": 1, "denied": 0},
        "b": {"allowed": 0, "denied": 1},
    }
    with db._transaction() as cur:
        cur.execute(
            "UPDATE maple_policy.decisions SET recorded = clock_timestamp() "
            "- interval '1 day' WHERE node='a'"
        )
    assert owner.report() == {"b": {"allowed": 0, "denied": 1}}
    assert owner.maintain() == 1
    assert owner.maintain() == 0
    assert runtime.acknowledge(version=2, node="b", allowed=False)
    assert owner.report() == {"b": {"allowed": 0, "denied": 2}}


def test_reject_preexisting_authority_and_invalid_snapshot(db: Database) -> None:
    owner = PolicyAuthority(db, tenant="lab")
    owner.install(retention_seconds=60)
    owner.publish(expected_version=0, grants=_GRANTS, rules=_RULES)
    name = "writer_" + uuid4().hex
    with db._transaction() as cur:
        cur.execute(f'CREATE ROLE "{name}" LOGIN')
        cur.execute(f'GRANT UPDATE(grants) ON maple_policy.state TO "{name}"')
        cur.execute(
            "UPDATE maple_policy.state SET rules=jsonb_build_array('{}'::jsonb) "
            "WHERE version=1"
        )
    with pytest.raises(DurableError, match="INVALID_GRANT"):
        owner.grant_runtime(name)
    with pytest.raises(DurableError, match="INVALID_POLICY"):
        owner.current()
