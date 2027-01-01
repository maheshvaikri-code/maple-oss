"""Private registered task delivery through the actual component hosts."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from pathlib import Path
from threading import Event
from types import SimpleNamespace

import pytest

from maple.agent_harness import AgentHarness
from maple.core.mailbox import MailboxError, PeerBinding, encode_message
from maple.durable import Database, DurableError
from maple.durable.registry import Registry
from tests import test_production_gate
from tests.mailbox.test_profile import DEST, SOURCE, request
from tools._production_gate import control
from tools._production_manifest import load
from tools._production_service import worker
from tools._production_tasks import TaskRoute, triage_handlers, triage_manifest

owner = test_production_gate.owner
pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX private journal")


@pytest.fixture
def route(tmp_path: Path) -> TaskRoute:
    path = tmp_path / "manifest"
    path.touch(mode=0o600)
    path.write_text(json.dumps(triage_manifest("red", "private", "r1")))
    return TaskRoute(
        Database("none", "none"),
        load(path),
        "triage@r1",
        "red",
        "private",
        PeerBinding("a", "b", SOURCE, DEST),
        AgentHarness.synthetic(tmp_path / "runs.db"),
    )


def test_untrusted_tasks_refused_before_io(route: TaskRoute) -> None:
    with pytest.raises(PermissionError):
        replace(route, workspace="different")
    with pytest.raises(PermissionError):
        replace(route, tenant="blue")
    with pytest.raises(MailboxError, match="UNAUTHORIZED_ORIGIN"):
        route.mailbox("elsewhere.example", encode_message(request()))
    with pytest.raises(ValueError, match="text task"):
        route.mailbox(SOURCE.domain, encode_message(request("STANDING_TASK")))
    msg = request()
    msg.payload["body"] = "é" * 2049
    with pytest.raises(ValueError, match="content"):
        route.mailbox(SOURCE.domain, encode_message(msg))
    host = route.harness
    uid = host.submit("alice", "Review access", "review")["id"]
    for principal in ["bob", "robin", "unknown"]:
        with pytest.raises(PermissionError):
            route.reviewed(principal, uid)
    host.step("alice", uid, 0)
    host.step("alice", uid, 2)
    with pytest.raises(PermissionError):
        route.reviewed("alice", uid)
    host.decide("robin", uid, 4, False)
    with pytest.raises(PermissionError):
        route.reviewed("alice", uid)


def _activate(owner: Database, route: TaskRoute) -> TaskRoute:
    item = route.bundle.select(route.capability)
    item.define(owner)
    owner.grant("runner", "private", "worker", item.capability)
    Registry(replace(owner, user="runner"), "private").register(
        "live", [item.capability]
    )
    control(replace(owner, user="publisher"), item, "propose", 0)
    control(replace(owner, user="reviewer"), item, "approve", 1)
    return replace(route, db=replace(owner, user="sender"))


@pytest.mark.durable
def test_task_recovery(owner: Database, route: TaskRoute, tmp_path: Path) -> None:
    route = _activate(owner, route)
    item = route.bundle.select(route.capability)
    host = route.harness
    uid = host.submit("alice", "Review billing", "ticket")["id"]
    host.step("alice", uid, 0)
    host.step("alice", uid, 2)
    result = host.decide("robin", uid, 4, True)
    first = route.reviewed("alice", uid)
    reopened = replace(route, harness=AgentHarness.synthetic(tmp_path / "runs.db"))
    assert reopened.reviewed("alice", uid) == first
    msg = request()
    msg.payload["body"] = "Review payment"
    raw = encode_message(msg)
    second = route.mailbox(SOURCE.domain, raw)
    assert second != first
    msg.payload["subject"] = "different"
    with pytest.raises(DurableError, match="RUN_CONFLICT"):
        route.mailbox(SOURCE.domain, encode_message(msg))
    control(replace(owner, user="publisher"), item, "pause", 2)
    assert reopened.mailbox(SOURCE.domain, raw) == second
    with pytest.raises(DurableError, match="PLAN_MISMATCH"):
        triage_handlers(test_production_gate.FIRST)
    assert (
        worker(
            replace(owner, user="runner"),
            item,
            "run",
            triage_handlers(item),
            Event(),
            max_steps=4,
        )
        == 4
    )
    for run_id, body, queue in [
        (first, result["frames"][-1]["text"], "general"),
        (second, "Review payment", "finance"),
    ]:
        status = item.plan.status(route.db, run_id)
        assert status["state"] == "completed"
        state = status["checkpoint"]["state"]
        assert state["task"] == body
        assert state["queue"] == queue


@pytest.mark.durable
def test_a2a_identity(owner: Database, route: TaskRoute) -> None:
    pytest.importorskip("requests")
    from maple.adapters.a2a_adapter import A2AAdapter

    adapter = A2AAdapter(SimpleNamespace(agent_id="b"), {})
    route = _activate(owner, route)
    msg = request()
    raw = encode_message(msg)
    carrier = dict(
        id=str(msg.message_id),
        sender="a",
        receiver="b",
        task=dict(type="TASK_REQUEST", parameters=dict(envelope=raw.decode())),
    )
    wire = json.dumps(carrier).encode()
    with pytest.raises(PermissionError):
        route.a2a(
            adapter, SOURCE.domain, json.dumps(dict(carrier, sender="other")).encode()
        )
    with pytest.raises(ValueError, match="carrier"):
        route.a2a(
            adapter, SOURCE.domain, json.dumps(dict(carrier, token="other")).encode()
        )
    with pytest.raises(MailboxError, match="UNAUTHORIZED_ORIGIN"):
        route.a2a(adapter, "bad.example", wire)
    with pytest.raises(PermissionError):
        route.a2a(
            adapter,
            SOURCE.domain,
            json.dumps(
                dict(carrier, id="0a320fc3-3199-465f-a6f2-000000000002")
            ).encode(),
        )
    rid = route.a2a(adapter, SOURCE.domain, wire)
    assert rid == route.mailbox(SOURCE.domain, raw)
