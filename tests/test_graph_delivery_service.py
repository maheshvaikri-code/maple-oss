"""Exercise the disposable graph service with its real project meter and worker."""

from __future__ import annotations

import importlib.util
import json
import os
import secrets
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, contextmanager
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import Any, Iterator

import pytest

from maple.durable import Database
from tests._studio_graph_lifecycle import Lifecycle, _writes
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import TENANT, WORKSPACE, _provision

_Row = dict[str, Any]


def test_offline_outputs_are_exact_and_typed() -> None:
    kinds = dict(
        duplicate="boolean",
        supplier_ok="boolean",
        total="number",
        count="integer",
        choice="string",
        receipt="string",
    )
    node = dict(writes=list(kinds), select="choice", routes={"z": "left", "a": "right"})
    assert _writes(node, kinds) == dict(
        duplicate=False,
        supplier_ok=True,
        total=1,
        count=1,
        choice="z",
        receipt="synthetic",
    )
    assert _writes({}, kinds) == {}


def test_refuse_production_and_remote_database() -> None:
    db = Database("owner", "workflows", host="example.invalid")
    with ExitStack() as stack:
        for stage, owner in (
            ("production", replace(db, host=None, unix_sock="/tmp/db")),
            ("development", db),
        ):
            with pytest.raises(ValueError):
                Lifecycle(
                    owner, stack, TENANT, WORKSPACE, stage, secrets.token_urlsafe()
                )


def test_scoped_lifecycle(monkeypatch: pytest.MonkeyPatch) -> None:
    if (
        importlib.util.find_spec("pg8000") is None
        or not shutil.which("initdb")
        or not shutil.which("pg_ctl")
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("private local PostgreSQL tools required")
    with tempfile.TemporaryDirectory(prefix="gd-") as root, ExitStack() as stack:
        owner, make = _provision(
            Path(root), stack, TENANT, WORKSPACE, unified=True, workbench=False
        )
        key = secrets.token_urlsafe()
        service = Lifecycle(
            replace(owner, database="workflows"),
            stack,
            TENANT,
            WORKSPACE,
            "development",
            key,
        )
        author, reviewer = make("author"), make("reviewer")
        graph = getattr(author, "lab_graph")
        lab = graph.__self__

        def design(**body: Any) -> _Row:
            return dict(graph(TENANT, WORKSPACE, "author", body))

        def edit(**body: Any) -> _Row:
            return service.request(author, body)

        def review(**body: Any) -> _Row:
            return service.request(reviewer, body)

        assert edit(op="catalog") == dict(deployments=[], canSubmit=True)
        assert not review(op="overview")["canSubmit"]
        bad: _Row
        for bad in (
            dict(op=[]),
            dict(op="overview", key=key),
            dict(op="propose", version=True),
        ):
            assert "error" in edit(**bad)
        original = author._runtime
        author._runtime = replace(original, unix_sock="/tmp/elsewhere")
        with pytest.raises(PermissionError):
            edit(op="overview")
        author._runtime = original
        doc = _invoice().document
        doc["policy"]["tenant"] = "studio"
        assert design(op="save", document=doc, base=0)["version"] == 1
        with pytest.raises(PermissionError):
            review(op="propose", version=1)
        assert "error" in edit(op="propose", version=1)
        sim = dict(
            op="simulate",
            inputs=dict(amount=12500),
            outputs={"release": {"receipt": "private"}},
            approve=False,
            fault=None,
        )
        assert design(version=1, **sim)["status"] == "interrupted"
        assert design(op="save", document=doc, base=1)["version"] == 2
        assert "error" in edit(op="propose", version=2)
        release = edit(op="propose", version=1)["releases"][0]
        assert release["state"] == "pending" and release["simulation"] == 1
        decide = dict(
            op="decide",
            version=1,
            fingerprint=release["fingerprint"],
            approve=True,
            key=key,
        )
        with pytest.raises(PermissionError):
            edit(**decide)
        assert "error" in review(**dict(decide, key="bad"))
        assert "error" in review(**dict(decide, fingerprint="bad"))
        assert "error" in review(**dict(decide, approve=1))
        run = dict(capability=release["capability"], runId="first")
        submit = dict(op="submit", **run, inputs={"amount": 12500})
        assert "error" in edit(**submit)
        assert not edit(op="catalog")["deployments"]
        assert review(**decide)["releases"][0]["state"] == "approved"
        assert "error" in review(**dict(decide, approve=False))
        assert design(version=2, **dict(sim, approve=True))["status"] == "completed"
        second = edit(op="propose", version=2)["releases"][0]
        assert (
            review(
                **dict(
                    decide, version=2, fingerprint=second["fingerprint"], approve=False
                )
            )["releases"][0]["state"]
            == "rejected"
        )
        assert len(edit(op="catalog")["deployments"]) == 1
        with pytest.raises(PermissionError):
            review(**submit)
        before = lab.project_meter(None, None)["used"]
        for bad in (
            dict(inputs={"amount": True}),
            dict(runId="/invalid"),
            dict(capability=[]),
            dict(worker="injected"),
        ):
            assert "error" in edit(**dict(submit, **bad))
        assert lab.project_meter(None, None)["used"] == before
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: edit(**submit), range(2)))
        assert all(row["runId"] == "first" for row in results)
        lab.project_meter(32, True)
        assert "budget" in edit(**dict(submit, runId="second"))["error"]
        assert "error" in edit(**dict(submit, inputs={"amount": 1}))
        assert edit(**submit)["runId"] == "first"
        assert lab.project_meter(None, None)["used"] == before + 1

        def wait_for(state: str) -> _Row:
            deadline = monotonic() + 10
            while True:
                row = review(op="overview")["runs"][0]
                if row["state"] == state:
                    return dict(row)
                assert monotonic() < deadline, row
                sleep(0.05)

        pending = wait_for("awaiting_approval")
        assert (
            pending["decision"] and edit(op="overview")["runs"][0]["decision"] is None
        )
        assert "decision" not in review(op="status", **run)
        approve = dict(
            op="approve", runId="first", key=key, decision=pending["decision"]
        )
        with pytest.raises(PermissionError):
            edit(**approve)
        assert "error" in review(**dict(approve, key="wrong"))
        assert "error" in review(**dict(approve, decision="wrong"))
        # Pin the first reader's snapshot, then approve on a separate connection
        # before the nested progress query reads the state. Only this overview
        # should still show the original pending decision.
        transaction = Database._transaction
        interleaved = False

        @contextmanager
        def during_read(db: Database) -> Iterator[Any]:
            with transaction(db) as cur:
                if db is service._reader and not interleaved:
                    execute = cur.execute

                    def before_progress(sql: str, *args: Any) -> Any:
                        nonlocal interleaved
                        if "maple_v1.graph_progress" in sql:
                            interleaved = True
                            execute(
                                "SELECT request_id FROM maple_v1.guard_runs "
                                "WHERE workspace=%s AND rid=%s",
                                (WORKSPACE, "first"),
                            )
                            assert cur.fetchone()[0] == pending["decision"]
                            assert "runs" in review(**approve)
                        return execute(sql, *args)

                    cur.execute = before_progress
                yield cur

        with monkeypatch.context() as patch:
            patch.setattr(Database, "_transaction", during_read)
            pinned = service._runs(author=False)[0]
        assert interleaved
        assert pinned["state"] == "awaiting_approval"
        assert pinned["decision"] == pending["decision"]
        assert "error" in review(**approve)
        completed = wait_for("completed")
        assert completed["decision"] is None and completed["events"]
        raw = json.dumps(edit(op="overview"))
        for secret in (
            key,
            "private",
            '"amount"',
            pending["decision"],
            "checkpoint",
            "request_id",
        ):
            assert secret not in raw
        assert edit(op="status", **run)["state"] == "completed"
        lab.project_meter(32, False)
        monkeypatch.setattr("tests._studio_graph_lifecycle._MAX_RUNS", 1)
        monkeypatch.setattr("tests._studio_graph_lifecycle._MAX_RELEASES", 2)
        assert "full" in edit(**dict(submit, runId="second"))["error"]
        assert "full" in edit(op="propose", version=3)["error"]
        assert edit(**submit)["state"] == "completed"
        assert lab.project_meter(None, None)["used"] == before + 1
