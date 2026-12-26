"""Running nodes must see revocation without process restarts."""

from __future__ import annotations

import multiprocessing
import secrets
from contextlib import closing
from dataclasses import replace
from multiprocessing.connection import Connection
from pathlib import Path
from time import time
from uuid import uuid4

import pytest

from maple.durable import Database
from maple.security._authority import PolicyAuthority
from maple.security._distributed_policy import DistributedPolicy
from maple.security.access_token import Identity
from maple.security.governance import AuditJournal, Grant, Rule

pytestmark = pytest.mark.durable


def _node(db: Database, folder: Path, alias: str, pipe: Connection) -> None:
    with pipe:
        journal = AuditJournal(
            folder / alias,
            tenant="one",
            key=secrets.token_bytes(32),
            retention_seconds=120,
        )
        policy = DistributedPolicy(
            authority=PolicyAuthority(db, tenant="one"),
            node=alias,
            journal=journal,
            review=lambda _: None,
        )
        actor = Identity(
            "one", "actor", "cli", "session", ("jobs:read",), int(time()) + 120
        )
        while pipe.recv():
            result = policy.authorize(
                actor, "GET", ("v1", "jobs"), "jobs:read", record=True
            )
            pipe.send((result, [r.version for r in journal.snapshot()]))


def test_revocation_across_running_nodes(durable_db: Database, tmp_path: Path) -> None:
    name = "isolated_" + uuid4().hex
    with closing(durable_db.connect()) as conn, closing(conn.cursor()) as cur:
        conn.autocommit = True
        cur.execute(f'CREATE DATABASE "{name}"')
    db = replace(durable_db, database=name)
    owner = PolicyAuthority(db, tenant="one")
    owner.install(retention_seconds=120)
    owner.grant_runtime("maple_test_client")
    owner.publish(
        expected_version=0,
        grants=(Grant("actor", "cli", "reader", "ops", "internal", int(time()) + 120),),
        rules=(Rule("reader", "GET", ("v1", "jobs"), "jobs:read", "ops", "internal"),),
    )
    ctx = multiprocessing.get_context("spawn")
    nodes = []
    try:
        for alias in ("east", "west"):
            parent, child = ctx.Pipe()
            proc = ctx.Process(
                target=_node,
                args=(replace(db, user="maple_test_client"), tmp_path, alias, child),
            )
            proc.start()
            child.close()
            nodes.append((proc, parent))
        for allowed in (True, False):
            if not allowed:
                assert owner.publish(expected_version=1, grants=(), rules=()) == 2
            for _, pipe in nodes:
                pipe.send(True)
            for _, pipe in nodes:
                assert pipe.poll(20)
                assert pipe.recv() == (allowed, [1] if allowed else [1, 2])
        for _, pipe in nodes:
            pipe.send(False)
        for proc, _ in nodes:
            proc.join(10)
            assert proc.exitcode == 0
        assert owner.report() == {
            alias: {"allowed": 1, "denied": 1} for alias in ("east", "west")
        }
    finally:
        for proc, pipe in nodes:
            pipe.close()
            if proc.is_alive():
                proc.terminate()
                proc.join(5)
            proc.close()
