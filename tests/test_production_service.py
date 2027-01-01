"""Production service contracts and repeat delivery on a private local cluster."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from threading import Event
from typing import Any
from unittest.mock import patch

import pytest

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import Deployment, install_dispatch
from tests import test_studio_shared
from tests.durable.test_graph_runtime import _document
from tools._production_gate import control, install
from tools._production_manifest import load
from tools._production_service import event, schedule, worker

cluster = test_studio_shared.cluster
pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX manifest required")


def _manifest() -> dict[str, Any]:
    return dict(
        schema=1,
        tenant="factory",
        workspace="orders",
        deployments=[dict(version="1", implementation="v1", document=_document())],
    )


def _write(path: Path, data: dict[str, Any]) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    path.chmod(0o600)
    return path


def test_strict_private_snapshot(tmp_path: Path) -> None:
    path = _write(tmp_path / "project", _manifest())
    bundle = load(path)
    item = bundle.select("invoice@1")
    assert (bundle.tenant, bundle.workspace) == ("factory", item.workspace)
    assert bundle.deployments == (item,)
    with pytest.raises(DurableError, match="UNKNOWN_CAPABILITY"):
        bundle.select("invoice@2")
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(DurableError, match="INVALID_MANIFEST"):
        load(link)
    path.chmod(0o640)
    with pytest.raises(DurableError, match="INVALID_MANIFEST"):
        load(path)
    path.chmod(0o600)
    os.link(path, tmp_path / "other")
    with pytest.raises(DurableError, match="INVALID_MANIFEST"):
        load(path)
    path.write_bytes(b"{}")
    assert (
        item.plan.fingerprint
        == Deployment(_document(), "orders", "1", "v1").plan.fingerprint
    )


def test_bad_manifest_fails_closed(tmp_path: Path) -> None:
    obj = _manifest()
    entries = obj["deployments"]
    path = tmp_path / "project"
    invalid: list[dict[str, Any]] = [
        dict(schema=True),
        dict(tenant="../x"),
        dict(workspace=None),
        dict(password="private"),
        dict(deployments=[]),
        dict(deployments=entries * 2),
        dict(deployments=[dict(entries[0], handler="x.py")]),
        dict(deployments=[dict(entries[0], document={})]),
    ]
    for changes in invalid:
        with pytest.raises(DurableError, match="^INVALID_MANIFEST$"):
            load(_write(path, {**obj, **changes}))
    path.write_text(json.dumps(obj).replace('"schema": 1', '"schema": 1, "schema": 1'))
    with pytest.raises(DurableError, match="INVALID_MANIFEST"):
        load(path)
    path.write_bytes(b" " * (4 * 1024 * 1024) + json.dumps(obj).encode())
    with pytest.raises(DurableError, match="INVALID_MANIFEST"):
        load(path)


def test_invalid_triggers_before_io() -> None:
    db = Database("unused", "unused")
    item = Deployment(_document(), "orders", "1", "v1")
    for source, key in [("", "a"), ("queue", " "), ("queue", "é" * 257)]:
        with pytest.raises(DurableError, match="INVALID_TRIGGER"):
            event(db, item, source, key, {})
    for seconds in (True, 0, 86401):
        with pytest.raises(DurableError, match="INVALID_TRIGGER"):
            schedule(db, item, "daily", seconds, {}, Event())
    stop = Event()
    stop.set()
    assert schedule(db, item, "daily", 60, {}, stop) == 0


@pytest.mark.durable
def test_disposable_repeat_delivery_and_execution(cluster: Database) -> None:
    item = Deployment(_document(), "orders", "1", "v1")
    cluster.install()
    install_dispatch(cluster)
    install(cluster, item.workspace)
    item.define(cluster)
    with cluster._transaction() as cur:
        cur.execute("CREATE ROLE svc_operator LOGIN")
        cur.execute("CREATE ROLE svc_approver LOGIN")
        cur.execute("CREATE ROLE svc_submit LOGIN")
        cur.execute("CREATE ROLE svc_worker LOGIN")
    cluster.grant("svc_submit", item.workspace, "submitter")
    cluster.grant("svc_worker", item.workspace, "worker", item.capability)
    cluster.grant("svc_operator", item.workspace, "operator")
    cluster.grant("svc_approver", item.workspace, "approver")
    operator = replace(cluster, user="svc_operator")
    approver = replace(cluster, user="svc_approver")
    client = replace(cluster, user="svc_submit")
    runner = replace(cluster, user="svc_worker")
    state = {"amount": 12}
    mismatch = Deployment(_document(), "orders", "1", "other")
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        worker(runner, mismatch, "node", {}, Event())
    with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
        event(client, item, "queue", "42", state)
    control(operator, item, "propose", 0)
    stop = Event()
    ids: set[str] = set()

    def on_idle(timeout: float) -> None:
        if ids:
            stop.set()
            return
        control(approver, item, "approve", 1)
        with pytest.raises(DurableError, match="FORBIDDEN"):
            event(runner, item, "queue", "42", state)
        with pytest.raises(DurableError, match="INVALID_INPUT"):
            event(client, item, "queue", "42", {"amount": "12"})
        rid = event(client, item, "queue", "42", state)
        assert rid == event(client, item, "queue", "42", state)
        with pytest.raises(DurableError, match="RUN_CONFLICT"):
            event(client, item, "queue", "42", {"amount": 13})
        clock = [121.0]
        timer = Event()

        def tick(delay: float) -> None:
            clock[0] += delay

        with patch(
            "tools._production_service.time", side_effect=lambda: clock[0]
        ), patch.object(timer, "wait", side_effect=tick):
            assert schedule(client, item, "queue", 60, state, timer, max_slots=2) == 2
            assert schedule(client, item, "queue", 60, state, timer, max_slots=1) == 1
        control(operator, item, "pause", 2)
        assert event(client, item, "queue", "42", state) == rid
        with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
            event(client, item, "queue", "43", state)
        with cluster._transaction() as cur:
            cur.execute("SELECT rid FROM maple_v1.guard_runs WHERE workspace='orders'")
            ids.update(row[0] for row in cur.fetchall())
        assert len(ids) == 3 and rid in ids

    observed = []

    def pay(ctx: Any) -> None:
        observed.append(ctx.state["amount"])

    with patch.object(stop, "wait", side_effect=on_idle):
        assert (
            worker(runner, item, "node", {"check": lambda ctx: {}, "pay": pay}, stop)
            == 6
        )
    assert observed == [12, 12, 12]
    for run in ids:
        assert item.plan.status(client, run)["state"] == "completed"
