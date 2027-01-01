"""Dedicated managed release sessions against disposable PostgreSQL."""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from threading import Thread

import pytest

from maple.durable import Database, DurableError
from tests import test_production_gate as gate
from tests import test_studio_identity as auth
from tools._production_manifest import Bundle
from tools._studio_graph_runtime import ReleaseDesk
from tools._studio_identity import Identity
from tools.management_studio import StudioServer

owner = gate.owner
account = auth.account
BUNDLE = Bundle("tenant", gate.WS, (gate.FIRST,))
PROPOSAL = dict(
    op="propose",
    capability=gate.FIRST.capability,
    revision=0,
    fingerprint=gate.FIRST.plan.fingerprint,
    confirm=True,
)


def test_release_sessions_are_separate_and_confirmed(owner: Database) -> None:
    db = replace(owner, user="publisher")
    operator = ReleaseDesk(db, BUNDLE, "operator")
    approver = ReleaseDesk(replace(owner, user="reviewer"), BUNDLE, "approver")
    with pytest.raises(ValueError, match="managed identity"):
        StudioServer(operator)
    with pytest.raises(ValueError):
        ReleaseDesk(db, replace(BUNDLE, workspace="other"), "operator")
    with pytest.raises(PermissionError):
        ReleaseDesk(db, BUNDLE, "approver")
    for role in ("author", "reviewer", "read", "approver"):
        with pytest.raises(PermissionError):
            operator.request(role, PROPOSAL)
    field: Mapping[str, object]
    for field in (
        dict(confirm=1),
        dict(revision=True),
        dict(workspace="other"),
        dict(health={}),
    ):
        with pytest.raises(ValueError):
            operator.request("operator", {**PROPOSAL, **field})
    for field in (
        dict(op="approve"),
        dict(op="submit"),
        dict(fingerprint="bad"),
        dict(capability=gate.SECOND.capability),
    ):
        with pytest.raises(PermissionError):
            operator.request("operator", {**PROPOSAL, **field})
    assert operator.request("operator", PROPOSAL) == {
        "revision": 1,
        "action": "propose",
    }
    with pytest.raises(DurableError, match="STALE_REVISION"):
        operator.request("operator", PROPOSAL)
    with pytest.raises(PermissionError):
        approver.request("approver", PROPOSAL)
    decision = dict(PROPOSAL, op="approve", revision=1)
    with pytest.raises(DurableError, match="NO_LIVE_WORKER"):
        approver.request("approver", decision)
    state = approver.request("approver", dict(op="readiness"))["deployments"][0]
    assert state["pending"] and state["alerts"] == ["NO_LIVE_WORKER"]
    assert state["health"]["queued"] == 0
    assert approver.request("approver", dict(decision, op="reject"))["revision"] == 2


def test_recheck_grants_before_each_mutation(owner: Database) -> None:
    db = replace(owner, user="publisher")
    desk = ReleaseDesk(db, BUNDLE, "operator")
    with owner._transaction() as cur:
        cur.execute("GRANT SELECT ON maple_v1.guard_runs TO publisher")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        desk.request("operator", PROPOSAL)
    with owner._transaction() as cur:
        cur.execute("REVOKE SELECT ON maple_v1.guard_runs FROM publisher")
    owner.grant("publisher", "elsewhere", "worker", "another")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        desk.request("operator", PROPOSAL)
    with pytest.raises(PermissionError):
        desk.snapshot()
    assert gate.control(db, gate.FIRST)["revision"] == 0


def test_changed_grant_during_control_rolls_back(owner: Database) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from time import monotonic, sleep

    db = replace(owner, user="publisher")
    desk = ReleaseDesk(db, BUNDLE, "operator")
    with ThreadPoolExecutor(max_workers=1) as pool:
        with owner._transaction() as cur:
            cur.execute("LOCK TABLE maple_v1.production_releases IN EXCLUSIVE MODE")
            response = pool.submit(desk.request, "operator", PROPOSAL)
            deadline = monotonic() + 2
            while True:
                cur.execute(
                    "SELECT EXISTS (SELECT FROM pg_locks WHERE NOT granted "
                    "AND relation='maple_v1.production_releases'::regclass)"
                )
                if cur.fetchone()[0]:
                    break
                assert monotonic() < deadline
                sleep(0.01)
            owner.grant("publisher", "elsewhere", "submitter")
        with pytest.raises(DurableError, match="FORBIDDEN"):
            response.result()
    assert gate.control(db, gate.FIRST)["revision"] == 0


def test_listener_rejects_unrelated_routes_origin_and_expired_token(
    owner: Database, account: tuple[Path, dict[str, str]]
) -> None:
    desk = ReleaseDesk(replace(owner, user="publisher"), BUNDLE, "operator")
    config = json.loads(account[0].read_text())
    config.update(
        tenant=BUNDLE.tenant, workspace=BUNDLE.workspace, operator="publisher"
    )
    with pytest.raises(ValueError):
        Identity(desk, config)
    identity = Identity(desk, dict(config, role="operator"))
    with StudioServer(desk, identity=identity) as server:
        thread = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.01})
        thread.start()
        try:
            code, result = auth.call(server, "/auth/login", account[1])
            assert code == 200
            token = result["token"]
            runtime = "/api/graph-runtime"
            for path in (
                "/api/control",
                "/api/propose",
                "/api/submissions",
                "/api/decide",
            ):
                assert auth.call(server, path, {}, token)[0] == 403
            assert (
                auth.call(server, runtime, PROPOSAL, token, "http://127.0.0.1:1")[0]
                == 403
            )
            assert auth.call(server, runtime, dict(op="submit"), token)[0] == 403
            assert auth.call(server, runtime, PROPOSAL, token)[0] == 200
            assert auth.call(server, runtime, PROPOSAL, token)[0] == 409
            assert auth.call(server, "/auth/logout", {}, token)[0] == 200
            assert auth.call(server, runtime, PROPOSAL, token)[0] == 403
        finally:
            server.shutdown()
            thread.join(3)
