"""Role, admission and transition checks on a private disposable authority."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from threading import Barrier
from typing import Iterator

import pytest

from maple.durable.db import Database, DurableError
from maple.durable.graph_runtime import Deployment, install_dispatch
from maple.durable.registry import Registry
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import _cluster
from tools._production_gate import control, grant_observer, install

WS = "private"
FIRST = _invoice(WS)


def _version(version: str) -> Deployment:
    doc = FIRST.document
    doc["policy"]["tenant"] = "studio"
    return Deployment(doc, WS, version, "alternate")


SECOND = _version("r2")


@pytest.fixture
def owner() -> Iterator[Database]:
    if (
        importlib.util.find_spec("pg8000") is None
        or not shutil.which("initdb")
        or not shutil.which("pg_ctl")
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("private local PostgreSQL tools required")
    with tempfile.TemporaryDirectory(prefix="pg-") as tmp, ExitStack() as stack:
        db = _cluster(Path(tmp) / "db", stack)
        db.install()
        install_dispatch(db)
        install(db, WS)
        with db._transaction() as cur:
            for role in ("publisher", "reviewer", "sender", "runner", "watcher"):
                cur.execute(f'CREATE ROLE "{role}" LOGIN')
        db.grant("publisher", WS, "operator")
        db.grant("reviewer", WS, "approver")
        db.grant("sender", WS, "submitter")
        FIRST.define(db)
        SECOND.define(db)
        db.grant("runner", WS, "worker", FIRST.capability)
        grant_observer(db, "watcher", FIRST)
        yield db


def test_invalid_arguments_before_io() -> None:
    db = Database("none", "none")
    with pytest.raises(DurableError, match="INVALID_WORKSPACE"):
        install(db, "../")
    for rev in (None, True, -1, 2**63):
        with pytest.raises(DurableError, match="INVALID_REVISION"):
            control(db, FIRST, "propose", rev)
    with pytest.raises(DurableError, match="INVALID_OPERATION"):
        control(db, FIRST, "force", 0)


def test_gate_roles_worker_loss_and_redaction(owner: Database) -> None:
    publisher = replace(owner, user="publisher")
    reviewer = replace(owner, user="reviewer")
    watcher = replace(owner, user="watcher")
    sender = replace(owner, user="sender")
    worker = replace(owner, user="runner")
    with pytest.raises(DurableError, match="UNTRUSTED_SCHEMA"):
        install(sender, WS)
    for login in (worker, watcher):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            control(login, SECOND)
    for login in (worker, watcher, reviewer, sender):
        with pytest.raises(DurableError, match="FORBIDDEN"):
            control(login, FIRST, "propose", 0)
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        control(publisher, _version("r1"), "propose", 0)
    assert control(watcher, FIRST)["revision"] == 0
    assert control(publisher, FIRST, "propose", 0)["pending"]
    owner.grant("publisher", WS, "approver")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        control(publisher, FIRST, "approve", 1)
    with pytest.raises(DurableError, match="INVALID_RELEASE"):
        control(reviewer, SECOND, "approve", 1)
    registry = Registry(worker, WS)
    token = registry.register("live", [FIRST.capability])
    assert control(sender, FIRST)["ready"]
    registry.withdraw("live", token)
    with pytest.raises(DurableError, match="NO_LIVE_WORKER"):
        control(reviewer, FIRST, "approve", 1)
    registry.register("replacement", [FIRST.capability])
    with owner._transaction() as cur:
        cur.execute("DELETE FROM maple_v1.grants WHERE principal='runner'")
    assert control(watcher, FIRST)["workers"] == 0
    with pytest.raises(DurableError, match="NO_LIVE_WORKER"):
        control(reviewer, FIRST, "approve", 1)
    status = control(reviewer, FIRST, "reject", 1)
    assert not status["pending"] and not status["active"]
    assert status == control(watcher, FIRST)
    assert [e["action"] for e in status["recent"]] == ["reject", "propose"]
    assert all(set(e) == {"action", "revision", "at"} for e in status["recent"])
    FIRST.plan.revoke(publisher)
    with pytest.raises(DurableError, match="POLICY_REVOKED"):
        control(publisher, FIRST, "propose", 2)


def test_activation_rollback_pause_and_drain(owner: Database) -> None:
    publisher = replace(owner, user="publisher")
    reviewer = replace(owner, user="reviewer")
    sender = replace(owner, user="sender")
    worker = replace(owner, user="runner")
    owner.grant("runner", WS, "worker", SECOND.capability)
    token = Registry(worker, WS).register("live", [FIRST.capability, SECOND.capability])
    plan = FIRST.plan
    body = json.dumps(dict(pin=plan.fingerprint, inputs=dict(amount=2)))
    with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
        sender.call("guard_action", WS, plan.cap, "direct", "submit", body)
    assert control(publisher, FIRST, "propose", 0)["revision"] == 1
    barrier = Barrier(2)

    def compete() -> str:
        barrier.wait(timeout=5)
        try:
            assert control(reviewer, FIRST, "approve", 1)["active"]
        except DurableError as exc:
            return exc.code
        return "ok"

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(compete) for _ in range(2)]
        assert sorted(f.result(timeout=10) for f in futures) == ["STALE_REVISION", "ok"]
    install(owner, WS)
    with sender._transaction() as cur:
        cur.execute(
            "SELECT maple_v1.guard_action(%s,%s,'direct','submit',%s)",
            (WS, plan.cap, body),
        )
        with owner._transaction() as lock:
            lock.execute(
                "SELECT revision FROM maple_v1.production_releases "
                "WHERE workspace=%s FOR UPDATE SKIP LOCKED",
                (WS,),
            )
            assert lock.fetchone() is None
    for revision, item, other in [(2, SECOND, FIRST), (4, FIRST, SECOND)]:
        assert control(publisher, item, "propose", revision)["pending"]
        assert control(sender, other)["active"]
        assert control(reviewer, item, "approve", revision + 1)["active"]
        with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
            other.plan.submit(sender, "blocked", {"amount": 2})
    assert not control(publisher, FIRST, "pause", 6)["active"]
    plan.submit(sender, "direct", {"amount": 2})
    with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
        plan.submit(sender, "fresh", {"amount": 2})
    handlers = {"prepare": lambda ctx: {}, "release": lambda ctx: {"receipt": "ok"}}
    for _ in range(2):
        plan.step(worker, "direct", "live", token, handlers)
    assert plan.status(sender, "direct")["state"] == "completed"


def test_unenrolled_remains_compatible_but_old_snapshot_cannot_bypass(
    owner: Database,
) -> None:
    deployment = _invoice("unmanaged")
    deployment.define(owner)
    owner.grant("sender", deployment.workspace, "submitter")
    sender = replace(owner, user="sender")
    deployment.plan.submit(sender, "existing", {"amount": 4})
    with pytest.raises(DurableError, match="NOT_ENROLLED"):
        control(sender, deployment)
    with pytest.raises(DurableError, match="DATABASE_ERROR|RELEASE_INACTIVE"):
        with sender._transaction() as cur:
            cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ")
            cur.execute("SELECT maple_v1.allowed('unmanaged','submitter')")
            assert cur.fetchone()[0]
            install(owner, deployment.workspace)
            cur.execute(
                "SELECT maple_v1.guard_action('unmanaged',%s,'late','submit',%s)",
                (
                    deployment.capability,
                    json.dumps(dict(pin=deployment.plan.fingerprint, inputs={})),
                ),
            )
    with pytest.raises(DurableError, match="RUN_NOT_FOUND"):
        deployment.plan.status(sender, "late")


def test_admission_trigger_limited_to_guard_runs(owner: Database) -> None:
    with owner._transaction() as cur:
        cur.execute(
            "SELECT prosecdef FROM pg_proc WHERE oid="
            "'maple_v1.production_admit()'::regprocedure"
        )
        assert cur.fetchone()[0] is False
    with pytest.raises(DurableError, match="FORBIDDEN"):
        with owner._transaction() as cur:
            cur.execute("CREATE TEMP TABLE unrelated (workspace text, cap text)")
            cur.execute(
                "CREATE TRIGGER wrong_table AFTER INSERT ON unrelated "
                "FOR EACH ROW EXECUTE FUNCTION maple_v1.production_admit()"
            )
            cur.execute("INSERT INTO unrelated VALUES ('test','private')")
