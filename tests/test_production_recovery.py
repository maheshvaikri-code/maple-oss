"""Bounded private exercise of release state and independent receipt recovery."""

from __future__ import annotations

import hashlib
import os
import shutil
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Timer
from time import monotonic

import pytest

from maple.autonomy.workflow import WorkflowContext
from maple.durable import Database, DurableError
from maple.durable.coordination import install_coordination
from maple.durable.evidence import capture, compare
from maple.durable.exchange import install_exchange
from maple.durable.graph_runtime import install_dispatch
from maple.durable.registry import Registry
from maple.durable.succession import install_succession
from tests.studio_graph_runtime_lab import _invoice
from tests.studio_lab import _cluster
from tools._production_gate import control, install
from tools._production_service import event, worker
from tools.durable_restore_drill import _manifest, _verified_server


@pytest.mark.durable
@pytest.mark.skipif(
    os.getenv("MAPLE_GRAPH_RESTORE") != "1" or os.name != "posix",
    reason="opt in to isolated PostgreSQL cold restore",
)
def test_paused_release_under_duplicate_load() -> None:
    """Recover already committed effects and queued work, preserving the pause."""
    count = 64
    item = _invoice("recovery")
    seen: list[int] = []

    def effect(ctx: WorkflowContext) -> dict[str, str]:
        amount = ctx.state["amount"]
        seen.append(amount)
        return {"receipt": f"result-{amount}"}

    def drain(db: Database, steps: int) -> None:
        stop = Event()
        timer = Timer(45, stop.set)
        timer.start()
        try:
            assert (
                worker(
                    replace(db, user="runner"),
                    item,
                    "drain",
                    {"prepare": lambda ctx: {}, "release": effect},
                    stop,
                    max_steps=steps,
                    interval=0.05,
                )
                == steps
            )
        finally:
            timer.cancel()
            timer.join()

    def burst(db: Database) -> list[str]:
        sender = replace(db, user="sender")

        def submit(n: int) -> str:
            return event(sender, item, "burst", str(n), {"amount": n})

        with ThreadPoolExecutor(max_workers=6) as clients:
            ids = list(clients.map(submit, [i for i in range(count) for _ in range(2)]))
        assert ids[::2] == ids[1::2]
        assert len(set(ids)) == count
        return ids[::2]

    with TemporaryDirectory(prefix="pq-", dir="/tmp") as tmp:
        root = Path(tmp)
        source = root / "db"
        with ExitStack() as stack:
            owner = _cluster(source, stack)
            owner.install()
            install_coordination(owner)
            install_exchange(owner)
            install_succession(owner)
            owner.grant(owner.user, item.workspace, "operator")
            install_dispatch(owner)
            install(owner, item.workspace)
            item.define(owner)
            with owner._transaction() as cur:
                for login in ("sender", "runner", "publisher", "checker"):
                    cur.execute(f"CREATE ROLE {login} LOGIN")
            owner.grant("sender", item.workspace, "submitter")
            owner.grant("runner", item.workspace, "worker", item.capability)
            owner.grant("publisher", item.workspace, "operator")
            owner.grant("checker", item.workspace, "approver")
            registry = Registry(replace(owner, user="runner"), item.workspace)
            token = registry.register("available", [item.capability])
            control(replace(owner, user="publisher"), item, "propose", 0)
            control(replace(owner, user="checker"), item, "approve", 1)
            registry.withdraw("available", token)
            start = monotonic()
            expected = burst(owner)
            accepted = monotonic() - start
            paused = control(replace(owner, user="publisher"), item, "pause", 2)
            assert not paused["active"] and paused["revision"] == 3
            # First pass through all pure preparation steps, then half the effects.
            drain(owner, count + count // 2)
            assert 0 < len(seen) < count
            committed = len(seen)
            evidence = capture(owner, item.workspace)
            digest = hashlib.sha256(evidence).hexdigest()
        backup = root / "backup"
        pin = _manifest(source)
        shutil.copytree(source, backup)
        start = monotonic()
        with _verified_server(backup, root / "restored", pin) as restored:
            assert (
                compare(restored, item.workspace, evidence, expected_sha256=digest)
                == ()
            )
            sender = replace(restored, user="sender")
            assert control(sender, item) == paused
            with pytest.raises(DurableError, match="RELEASE_INACTIVE"):
                event(sender, item, "burst", "new", {"amount": 999})
            with pytest.raises(DurableError, match="RUN_CONFLICT"):
                event(sender, item, "burst", "0", {"amount": 999})
            assert burst(restored) == expected
            drain(restored, count // 2)
            assert sorted(seen) == list(range(count))
            for n, rid in enumerate(expected):
                row = item.plan.status(sender, rid)
                assert row["state"] == "completed"
                assert row["checkpoint"]["state"]["receipt"] == f"result-{n}"
            print(
                f"clients=6 requests={4*count} unique={count} "
                f"before={committed} after={count-committed} "
                f"duplicate_effects=0 admission_s={accepted:.3f} "
                f"restore_reconcile_drain_s={monotonic()-start:.3f}"
            )
