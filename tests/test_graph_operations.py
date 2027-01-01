"""Exercise reviewer-only controls against real local guarded workers."""

from __future__ import annotations

import importlib.util
import os
import secrets
import shutil
import tempfile
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import Any

import pytest

from maple.durable.registry import Registry
from tests._studio_graph_lifecycle import Lifecycle
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import TENANT, WORKSPACE, _provision


def test_worker_controls(monkeypatch: pytest.MonkeyPatch) -> None:
    if (
        importlib.util.find_spec("pg8000") is None
        or not shutil.which("initdb")
        or not shutil.which("pg_ctl")
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("private local PostgreSQL tools required")
    with tempfile.TemporaryDirectory(prefix="go-") as root, ExitStack() as stack:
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
        doc = _invoice().document
        doc["policy"]["tenant"] = "studio"
        doc["graph"]["nodes"]["prepare"]["writes"] = ["tag"]
        doc["graph"]["state"]["tag"] = "string"

        def review(**body: Any) -> dict[str, Any]:
            return service.request(reviewer, body)

        def control(op: str, version: int = 2, **extra: Any) -> dict[str, Any]:
            row = next(
                r for r in review(op="overview")["releases"] if r["version"] == version
            )
            return dict(
                op="control-" + op,
                version=version,
                revision=row["revision"],
                fingerprint=row["fingerprint"],
                key=key,
                **extra,
            )

        assert review(op="overview")["metrics"]["meanCompletedMs"] is None
        for v in (1, 2):
            assert (
                graph(
                    TENANT,
                    WORKSPACE,
                    "author",
                    dict(op="save", document=doc, base=v - 1),
                )["version"]
                == v
            )
            assert (
                graph(
                    TENANT,
                    WORKSPACE,
                    "author",
                    dict(
                        op="simulate",
                        inputs={"amount": 1},
                        outputs={
                            "prepare": {"tag": "pinned"},
                            "release": {"receipt": "private"},
                        },
                        approve=True,
                        fault=None,
                        version=v,
                    ),
                )["status"]
                == "completed"
            )
            assert service.request(
                author,
                dict(
                    op="component-test",
                    version=v,
                    revision=0,
                    bindings=dict(
                        prepare=dict(kind="fixed", values=dict(tag="pinned"))
                    ),
                    suite=[
                        dict(
                            inputs={"amount": 1}, expect={"tag": "pinned"}, contains={}
                        )
                    ],
                ),
            )["evidence"]["passed"]
            row = service.request(author, dict(op="propose", version=v))["releases"][0]
            assert "error" in review(**control("pause", v))
            result = review(
                op="decide",
                key=key,
                version=v,
                fingerprint=row["fingerprint"],
                approve=True,
            )
            assert result["metrics"]["running"] == v
        disable = control("disable")
        with pytest.raises(PermissionError):
            service.request(author, disable)
        for bad in (
            dict(key="wrong"),
            dict(revision=True),
            dict(fingerprint="wrong"),
            dict(other=True),
        ):
            assert "error" in review(**dict(disable, **bad))
        assert not review(**disable)["releases"][0]["admitting"]
        assert "error" in review(**disable)
        submit = dict(
            op="submit",
            capability=row["capability"],
            runId="controlled",
            inputs={"amount": 1},
        )
        assert "error" in service.request(author, submit)
        assert review(**control("enable"))["releases"][0]["admitting"]
        assert not review(**control("pause"))["releases"][0]["running"]
        assert "error" in service.request(author, submit)
        assert review(**control("resume"))["releases"][0]["running"]
        assert "runId" in service.request(author, submit)
        assert "error" in review(
            **control("resolve", runId="controlled", evidence="bad input")
        )
        assert "error" in review(**control("sweep", runId="controlled"))
        deadline = monotonic() + 15
        while True:
            overview = review(op="overview")
            if overview["metrics"]["completed"]:
                break
            assert monotonic() < deadline, overview
            sleep(0.05)
        assert (
            service._releases[2].item.plan.status(service._sender, "controlled")[
                "checkpoint"
            ]["state"]["tag"]
            == "pinned"
        )
        assert overview["metrics"]["meanCompletedMs"] >= 0
        assert overview["runs"][0]["events"][0]["elapsedMs"] == 0
        assert "error" in review(**control("rollback", target=2, targetRevision=0))
        first = review(**control("disable", 1))["releases"][1]
        switched = review(
            **control("rollback", target=1, targetRevision=first["revision"])
        )
        assert [r["admitting"] for r in switched["releases"]] == [False, True]
        assert "error" in service.request(author, dict(submit, runId="new"))
        assert service.request(author, submit)["state"] == "completed"
        # Leave a real one-second lease after dispatching an effect. The
        # worker is stopped, so only an explicit sweep can reconcile it.
        assert not review(**control("pause"))["releases"][0]["running"]
        plan = service._releases[2].item.plan
        plan.submit(service._sender, "lost", {"amount": 1})
        db = replace(service._owner, user="graph_worker")
        registry = Registry(db, WORKSPACE)
        token = registry.register("lost-worker", [plan.cap])
        identity = dict(agent="lost-worker", token=token)
        lease = plan._call(db, "lost", "claim", ttl=1, **identity)
        assert plan._call(
            db,
            "lost",
            "dispatch",
            generation=lease["generation"],
            intent="fixture",
            **identity,
        )
        registry.withdraw("lost-worker", token)
        assert "error" in review(**control("retire"))
        assert "error" in review(**control("sweep", 1, runId="lost"))
        deadline = monotonic() + 5
        while True:
            sweep = review(**control("sweep", runId="lost"))
            if "error" not in sweep:
                break
            assert monotonic() < deadline, sweep
            sleep(0.05)
        assert sweep["metrics"]["reconciliation"] == 1
        assert "error" in review(**control("retire"))
        assert "error" in review(**control("resolve", runId="lost", evidence=""))
        result = review(**control("resolve", runId="lost", evidence="receipt-01"))
        assert result["runs"][0]["state"] == "resolved"
        assert [e["event"] for e in result["runs"][0]["events"]] == [
            "submit",
            "claim",
            "dispatch",
            "sweep",
            "resolve",
        ]
        assert review(**control("retire"))["releases"][0]["state"] == "retired"
        assert not service.request(
            author, dict(op="status", runId="controlled", capability=row["capability"])
        )["active"]
        assert "error" in review(**control("enable"))
        worker = service._releases[1].worker
        worker.kill()
        worker.join(5)
        assert not review(op="overview")["releases"][1]["running"]
        assert review(**control("replace", 1))["releases"][1]["running"]
        monkeypatch.setattr("tests._studio_graph_lifecycle._MAX_STARTS", 2)
        assert "error" in review(**control("replace", 1))
        assert "error" in review(**control("pause", 1))
        assert review(op="overview")["metrics"]["running"] == 1


def test_launcher_loss_stops_worker(monkeypatch: pytest.MonkeyPatch) -> None:
    from threading import Event
    from types import SimpleNamespace

    from tests._studio_graph_lifecycle import _WorkerStop

    alive = Event()
    alive.set()
    parent = SimpleNamespace(is_alive=alive.is_set)
    monkeypatch.setattr("multiprocessing.parent_process", lambda: parent)
    requested = Event()
    stop = _WorkerStop(requested)
    assert not stop.is_set()
    requested.set()
    assert stop.is_set()
    requested.clear()
    alive.clear()
    assert stop.is_set()
    monkeypatch.setattr("multiprocessing.parent_process", lambda: None)
    assert _WorkerStop(requested).is_set()
