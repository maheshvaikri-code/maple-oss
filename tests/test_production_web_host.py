"""Real Fleet, relay and guarded release, disposable synthetic inputs only."""

from __future__ import annotations

import json
import os
from dataclasses import replace
from importlib import import_module
from pathlib import Path
from threading import Event
from unittest.mock import patch
from uuid import uuid4

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.durable import Database, DurableError
from maple.durable.graph_runtime import install_dispatch
from tests import test_studio_shared
from tools._production_gate import control, install
from tools._production_manifest import load
from tools._production_service import worker
from tools.production_agent import manifest

cluster = test_studio_shared.cluster


@pytest.mark.durable
@pytest.mark.skipif(os.name != "posix", reason="Private POSIX Web stores")
def test_approved_web_records(
    cluster: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.syspath_prepend(
        str(Path(__file__).resolve().parents[1] / "apps/maple-web")
    )
    web = import_module("production_host")
    access = web.Access(cluster)
    access.install()
    runs = web.Runs(cluster, import_module("fleet_skills").registry("red", "alice"))
    runs.install()
    tmp_path.chmod(0o700)
    relay = web.Relay(tmp_path / "relay")

    def login(tenant: str, actor: str, role: str = "runner") -> str:
        subject = ("issuer", actor)
        return str(
            access.exchange(
                str(uuid4()), lambda _: subject, {subject: (tenant, actor, role)}
            )
        )

    token = login("red", "alice")
    path = tmp_path / "manifest"
    path.touch(mode=0o600)
    path.write_text(
        json.dumps(manifest("red", "orders", "r1", "http://127.0.0.1:8000/v1", "model"))
    )
    bundle = load(path)
    item = bundle.select("answer@r1")
    cluster.install()
    install_dispatch(cluster)
    install(cluster, item.workspace)
    item.define(cluster)
    with cluster._transaction() as cur:
        for login_name in ("sender", "releaser", "checker", "runner"):
            cur.execute(f"CREATE ROLE {login_name} LOGIN")
    cluster.grant("sender", "orders", "submitter")
    cluster.grant("releaser", "orders", "operator")
    cluster.grant("checker", "orders", "approver")
    cluster.grant("runner", "orders", "worker", item.capability)
    host = web.WebHost(
        access,
        runs,
        relay,
        replace(cluster, user="sender"),
        bundle,
        "orders",
        item.capability,
        "alice",
    )
    with pytest.raises(ValueError):
        replace(host, workspace="other")

    relay.register("red", "peer", "delivery", "partner.test")
    uid = relay.submit("red", "alice", str(uuid4()), "delivery")["id"]
    relay.accept("red", "peer", uid, 0, "delivery")
    review = relay.tick("red", uid, 1, lambda job: "review")
    reviewer = login("red", "auditor", "reviewer")
    pin = item.plan.fingerprint
    with pytest.raises(PermissionError):
        host.confirm_network(reviewer, uid, review["revision"], pin)
    completed = relay.decide("red", uid, review["revision"], True, lambda job: None)
    revision = completed["revision"]
    for bad in (
        token,
        login("red", "alice", "reviewer"),
        login("blue", "auditor", "reviewer"),
    ):
        with pytest.raises(PermissionError):
            host.confirm_network(bad, uid, revision, pin)
    with pytest.raises(PermissionError):
        host.confirm_network(reviewer, uid, revision - 1, pin)
    with pytest.raises(PermissionError):
        host.confirm_network(reviewer, uid, revision, "0" * 64)
    stale = host.confirm_network(reviewer, uid, revision, pin)
    with pytest.raises(PermissionError):
        stale(token, uuid4().hex)
    access.revoke(reviewer)
    with pytest.raises(PermissionError):
        stale(token, uid)
    reviewer = login("red", "auditor", "reviewer")
    with monkeypatch.context() as m:
        m.setattr(web, "monotonic", lambda: 1)
        expired = host.confirm_network(reviewer, uid, revision, pin)
        m.setattr(web, "monotonic", lambda: 31)
        with pytest.raises(PermissionError):
            expired(token, uid)
    with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
        host.confirm_network(reviewer, uid, revision, pin)(token, uid)

    for approved in (False, True):
        run = runs.submit(
            "red", "alice", "support", dict(topic="billing", units=3), str(uuid4())
        )["id"]
        for _ in range(2):
            runs.advance("red", "node")
        checkpoint = runs.get("red", run)
        assert checkpoint["status"] == "interrupted"
        with pytest.raises(PermissionError):
            host.fleet(token, run)
        runs.decide("red", "judge", run, checkpoint["digest"], approved, str(uuid4()))
        for _ in range(2):
            runs.advance("red", "node")
        assert runs.get("red", run)["status"] == "completed"
        if not approved:
            with pytest.raises(PermissionError):
                host.fleet(token, run)
    for invalid in (
        login("blue", "alice"),
        login("red", "bob"),
        login("red", "reviewer", "reviewer"),
    ):
        with pytest.raises(PermissionError):
            host.confirm_network(reviewer, uid, revision, pin)(invalid, uid)
        with pytest.raises(PermissionError):
            host.fleet(invalid, run)
    relay.configure("red", 0, 1, True)
    with pytest.raises(PermissionError):
        host.confirm_network(reviewer, uid, revision, pin)(token, uid)
    relay.configure("red", 1, 2, False)
    with pytest.raises(PermissionError):
        host.confirm_network(reviewer, uid, revision, pin)(token, uid)
    relay.configure("red", 2, 1, False)
    stop = Event()
    receipts: list[str] = []
    questions: list[str] = []
    operator = replace(cluster, user="releaser")
    control(operator, item, "propose", 0)

    def idle(delay: float) -> None:
        if receipts:
            stop.set()
            return
        control(replace(cluster, user="checker"), item, "approve", 1)
        deliver = host.confirm_network(reviewer, uid, revision, pin)
        receipts.extend([host.fleet(token, run), deliver(token, uid)])
        with pytest.raises(PermissionError):
            deliver(token, uid)
        assert len(set(receipts)) == 2
        control(operator, item, "pause", 2)
        restarted = replace(host, relay=web.Relay(tmp_path / "relay"))
        assert (
            restarted.confirm_network(reviewer, uid, revision, pin)(token, uid)
            == receipts[1]
        )
        assert restarted.fleet(token, run) == receipts[0]
        access.revoke(token)
        for submit, key in [
            (host.fleet, run),
            (host.confirm_network(reviewer, uid, revision, pin), uid),
        ]:
            with pytest.raises(PermissionError):
                submit(token, key)

    def answer(ctx: WorkflowContext) -> dict[str, str]:
        questions.append(ctx.state["question"])
        return {"answer": "ok"}

    with patch.object(stop, "wait", side_effect=idle):
        worker(
            replace(cluster, user="runner"),
            item,
            "node",
            {
                "measure": lambda ctx: {"size": len(ctx.state["question"])},
                "respond": answer,
            },
            stop,
        )
    assert sorted(questions) == [
        "Explain the next support steps for a delivery referral.",
        "List follow-up checks for a billing support case.",
    ]
    assert all(
        item.plan.status(host.sender, r)["state"] == "completed" for r in receipts
    )
