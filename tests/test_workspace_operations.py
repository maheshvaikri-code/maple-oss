"""Bounded inspection and single-winner operator closure against actual PostgreSQL."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from time import monotonic, sleep
from typing import Any

import pytest

from maple.durable import Database, DurableError
from tests.test_workspace_team import call
from tests.workspace_operations_lab import fail_router
from tests.workspace_runtime_lab import NODES, cluster, launch
from tools import _workspace_answer
from tools._workspace_engine import Uncertain, worker
from tools._workspace_enterprise import Enterprise
from tools._workspace_nodes import handlers
from tools._workspace_operations import operate, provision
from tools._workspace_runtime import DATABASE
from tools._workspace_state import Conflict

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)


def test_failed_run_across_gateways() -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    with cluster() as env, launch(env, initialize=True) as a, launch(
        env
    ) as b, ExitStack() as stack:
        sock = env["MAPLE_PG_SOCKET"]
        db = Database("owner", DATABASE, unix_sock=sock)
        keys = provision(db)
        red = keys["red"]
        fail_router(db)
        for node in NODES:
            stack.enter_context(launch(env, node))
        incident = operate(db, "red", red)["runs"][0]
        uid = incident["incident"]
        rev = incident["revision"]
        for key in [
            keys["blue"],
            a["tenants"]["red"]["robin"],
            b["tenants"]["red"]["alice"],
        ]:
            with pytest.raises(PermissionError):
                operate(db, "red", key, uid, close_revision=rev)
        with pytest.raises(Conflict):
            operate(db, "blue", keys["blue"], uid, close_revision=rev)
        with pytest.raises(Conflict):
            operate(db, "red", red, uid, close_revision=rev - 1)
        assert operate(db, "blue", keys["blue"])["runs"] == []
        graph = operate(db, "red", red, uid)
        assert [s["state"] for s in graph["stages"]] == [
            "failed",
            "not_started",
            "not_started",
        ]
        assert graph["stages"][0]["attempt"] == 3 and graph["closure"] is None
        assert graph["events"][-1]["kind"] == "failed"
        args = [
            sys.executable,
            "-m",
            "tools.workspace_operations",
            "--socket",
            sock,
            "--tenant",
            "red",
            "close",
            uid,
            "--revision",
            str(rev),
        ]
        diagram = subprocess.run(
            args[: args.index("close")] + ["inspect", uid, "--mermaid"],
            input=red,
            text=True,
            capture_output=True,
            timeout=12,
            check=True,
        ).stdout
        assert "router · failed · attempt 3" in diagram
        assert diagram.count(" --> ") == 2
        assert "refund" not in diagram and red not in diagram
        for token, ok in [(keys["blue"], False), (red, True), (red, False)]:
            response = subprocess.run(
                args, input=token, text=True, capture_output=True, timeout=12
            )
            assert (response.returncode == 0) == ok
            assert token not in response.stderr + response.stdout
            if ok:
                assert json.loads(response.stdout)["closure"]["state"] == "failed"
        assert operate(db, "red", red, uid)["events"] == graph["events"]
        body = dict(
            threadId="sample",
            runId="blocked",
            question="What is the refund policy?",
            document="",
        )
        for gateway in (a, b):
            author = gateway["tenants"]["red"]["alice"]
            call(gateway["url"], author, "/work", body, (409,))
            call(
                gateway["url"],
                author,
                "/work-stream",
                dict(body, question="track"),
                (409,),
            )
        for tenant, request in (
            ("blue", body),
            ("red", dict(body, runId="independent")),
        ):
            saved = call(b["url"], b["tenants"][tenant]["alice"], "/work", request)
            assert len(saved["items"]) == 1
            assert saved["items"][0]["source"] == "Returns policy"
        success = operate(db, "red", red)["runs"][0]
        assert success["state"] == "succeeded"
        with pytest.raises(Conflict):
            operate(
                db, "red", red, success["incident"], close_revision=success["revision"]
            )


def test_uncertain_is_preserved_and_never_retried(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    calls = []

    def malformed(*args: Any) -> dict[str, Any]:
        calls.append(True)
        return {}

    monkeypatch.setattr(_workspace_answer, "_request", malformed)
    model = "qwen3-1.7b"
    with cluster() as env, ExitStack() as stack:
        monkeypatch.delenv("MAPLE_PG_HOST", raising=False)
        for name, value in env.items():
            monkeypatch.setenv(name, value)
        team = Enterprise.open_lab(True, None, runtime=True, model=model)
        db = team.store._db
        with pytest.raises(PermissionError):
            provision(db)
        team.bind("synthetic-keys")
        key = provision(db)["red"]
        bound = handlers("red", model)
        workers = [
            stack.enter_context(worker(db, "red", model, n, n, bound[n])) for n in NODES
        ]
        body = dict(
            threadId="secretthread",
            runId="secretrun",
            question="private refund",
            document="",
        )
        with ThreadPoolExecutor(2) as pool:
            future = pool.submit(team.work, "red", "alice", body)
            deadline = monotonic() + 10
            for agent in workers:
                while not agent.run_once():
                    assert monotonic() < deadline
                    sleep(0.025)
            with pytest.raises(Uncertain):
                future.result(timeout=5)
            item = operate(db, "red", key)["runs"][0]
            uid, rev = item["incident"], item["revision"]
            before = operate(db, "red", key, uid)
            assert before["state"] == "needs_reconciliation"
            assert before["stages"][-1]["policy"] == "opaque"
            assert before["stages"][-1]["state"] == "uncertain"
            with db._transaction() as cur:
                cur.execute("""INSERT INTO maple_workspace_v1.jobs VALUES
                    ('red','held','secretthread','secretrun','evaluator',
                     clock_timestamp()+interval '1 minute')""")
            with pytest.raises(Conflict):
                operate(db, "red", key, uid, close_revision=rev)
            with db._transaction() as cur:
                cur.execute(
                    "UPDATE maple_workspace_v1.jobs SET expires=clock_timestamp() "
                    "WHERE lease='held'"
                )
            attempts = [
                pool.submit(operate, db, "red", key, uid, close_revision=rev)
                for _ in range(2)
            ]
            assert sum(isinstance(a.exception(), Conflict) for a in attempts) == 1
        after = operate(db, "red", key, uid)
        assert after["closure"]["revision"] == rev
        assert dict(after, closure=None) == before
        assert all(
            text not in json.dumps(after)
            for text in [key, "secret", "private", "alice", "refund"]
        )
        assert team.read("red", "alice")["runtime"]["pending"] is None
        with pytest.raises(DurableError, match="CLOSED_SUBMISSION"):
            team.work("red", "alice", body)
        assert not workers[-1].run_once()
        assert calls == [True] and team.store.report("red") == []
        with pytest.raises(DurableError, match="AUDIT_IMMUTABLE"):
            with db._transaction() as cur:
                cur.execute("UPDATE maple_workspace_v1.closures SET revision=1")


def test_refuse_other_database(tmp_path: Path) -> None:
    for db in (
        Database("owner", DATABASE, host="localhost"),
        Database("owner", "other", unix_sock=str(tmp_path / "socket")),
    ):
        with pytest.raises(PermissionError):
            operate(db, "red", "invalid")


def test_malformed_durable_collision_cannot_retire_reservation() -> None:
    """Even matching visible identifiers do not prove a matching submission."""
    from maple.durable import DurableClient
    from tools._workspace_engine import _plan
    from tools._workspace_pg import TeamStore

    pytest.importorskip("pg8000")
    with cluster() as env, launch(env, initialize=True):
        db = Database("owner", DATABASE, unix_sock=env["MAPLE_PG_SOCKET"])
        key = provision(db)["red"]
        client = DurableClient(db, "red")
        bad = dict(
            tenant="red",
            actor="alice",
            thread="sample",
            run="blocked",
            parent=None,
            question="refund",
            model=None,
        )
        uid = client.submit("blocked", "handbook", "v1-pure", bad, _plan(None))[
            "run_id"
        ]
        with worker(
            db, "red", None, "router", "test", handlers("red", None)["router"]
        ) as agent:
            deadline = monotonic() + 15
            while client.status(uid)["state"] != "failed":
                assert monotonic() < deadline
                if not agent.run_once():
                    sleep(0.05)
        team = Enterprise(TeamStore(db), None, None, None, True)
        body = dict(threadId="sample", runId="blocked", question="refund", document="")
        with pytest.raises(Conflict):
            team.work("red", "alice", body)
        rev = client.status(uid)["revision"]
        with pytest.raises(Conflict):
            operate(db, "red", key, uid, close_revision=rev)
        assert team.read("red", "alice")["runtime"]["pending"] == body
        assert operate(db, "red", key, uid)["closure"] is None
