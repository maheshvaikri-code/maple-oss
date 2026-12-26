"""Cut a running worker's private database endpoint during a keyed effect."""

from __future__ import annotations

import socket
import sqlite3
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from dataclasses import replace
from pathlib import Path
from threading import Event
from time import monotonic, perf_counter_ns, sleep
from typing import Iterator

from examples.durable_ticket import post_update
from maple.durable import Database, DurableError, DurableWorker

from .durable_restore_drill import _client, _command, _reconcile, _server

_LEASE = 3


@contextmanager
def _isolate(endpoint: Path) -> Iterator[None]:
    # The server also listens in PGDATA. Only the first worker uses this path.
    live = endpoint.with_name("live")
    offline = endpoint.with_name("offline")
    with socket.socket(socket.AF_UNIX) as unavailable:
        unavailable.bind(str(offline))  # Real connect refusal, no listening process.
        endpoint.rename(live)
        try:
            offline.rename(endpoint)
            try:
                yield
            finally:
                endpoint.rename(offline)
        finally:
            live.rename(endpoint)


def _reject_stale(old: Database, fence: tuple[str, ...]) -> None:
    for name, args in (
        ("renew_task", (str(_LEASE),)),
        ("finish_task", ("success", "99")),
    ):
        try:
            old.call(name, *fence, *args)
        except DurableError as error:
            if error.code != "STALE_LEASE":
                raise
            print(f"reconnected {name} refused: {error.code}")
        else:
            raise RuntimeError(f"stale {name} accepted")


def _exercise(owner: Database, endpoint: Path, ledger: Path) -> dict[str, int]:
    old = replace(owner, user="first", unix_sock=str(endpoint))
    new = replace(owner, user="second")
    client = _client(owner)
    plan = [[{"name": "post", "policy": "keyed"}]]
    owner.define("lab", "ticket", "1", plan)
    receipt = client.submit("once", "ticket", "1", "access", plan)
    rid = receipt["run_id"]
    committed, release = Event(), Event()

    def blocked(payload: str, prior: object, key: str) -> int:
        result = post_update(ledger, key, payload, False)
        committed.set()
        if not release.wait(15):
            raise TimeoutError("replacement did not arrive")
        return result

    def recover(payload: str, prior: object, key: str) -> int:
        # Reconnect while the replacement still holds a live lease.
        partition.close()
        _reject_stale(old, fence)
        return post_update(ledger, key, payload, False)

    first = DurableWorker(old, "lab", "one", "ticket", "1", {"post": blocked}, _LEASE)
    second = DurableWorker(new, "lab", "two", "ticket", "1", {"post": recover})
    with first, second, ThreadPoolExecutor(1) as pool:
        attempt = pool.submit(first.run_once)
        try:
            if not committed.wait(5):
                raise RuntimeError("first provider call did not commit")
            with owner._transaction() as cur:
                cur.execute(
                    "SELECT incarnation,task_id,generation::text FROM maple_v1.tasks "
                    "WHERE run_id=%s AND state='leased' AND agent_id='one'",
                    (rid,),
                )
                token, tid, generation = cur.fetchone()
            fence = ("lab", "one", token, tid, generation)
            # Positive control for the same principal and original generation.
            old.call("renew_task", *fence, _LEASE)
            start = monotonic()
            with ExitStack() as partition:
                started = perf_counter_ns()
                partition.enter_context(_isolate(endpoint))
                if second.run_once():
                    raise RuntimeError("premature takeover")
                while not second.run_once():
                    if monotonic() - start > 8:
                        raise TimeoutError("did not recover")
                    sleep(0.05)
            print(f"takeover through completion: {monotonic()-start:.3f}s")
            if attempt.done():
                raise RuntimeError("first handler returned before release")
        finally:
            release.set()
        try:
            attempt.result(timeout=5)
        except DurableError as error:
            if error.code != "DATABASE_UNAVAILABLE":
                raise
            print(f"first worker renewal failed: {error.code}")
        else:
            raise RuntimeError("first worker missed connection loss")

    claims = [
        (e["agent_id"], e["generation"])
        for e in client.history(rid)
        if e["kind"] == "claimed"
    ]
    if claims != [("one", 1), ("two", 2)]:
        raise RuntimeError("unexpected ownership history")
    print(f"lease history: {claims}")
    if client.result(rid) != {"post": 1}:
        raise RuntimeError("unexpected recorded result")
    calls, updates = _verify_provider(ledger, tid)
    _reconcile(owner, {"once": receipt})
    recovery_ns = perf_counter_ns() - started
    print("2 keyed calls, 1 provider update, 1 recovered result")
    return {
        "recovery_ns": recovery_ns,
        "acknowledged": 1,
        "recovered": 1,
        "provider_calls": calls,
        "updates": updates,
    }


def _verify_provider(ledger: Path, tid: str) -> tuple[int, int]:
    with closing(sqlite3.connect(ledger)) as service:
        calls = service.execute("SELECT effect_key FROM calls").fetchall()
        updates = service.execute(
            "SELECT id,effect_key,category FROM updates"
        ).fetchall()
    if calls != [(tid,), (tid,)] or updates != [(1, tid, "access")]:
        raise RuntimeError("provider ledger mismatch")
    return len(calls), len(updates)


def _qualify() -> dict[str, int]:
    """Use a dedicated cluster with two Unix sockets and no TCP listener."""
    root = Path(tempfile.mkdtemp(prefix="maple-partition-", dir="/tmp"))
    print(f"private drill retained at {root}", flush=True)
    data = root / "data"
    _command(
        "initdb",
        "-D",
        str(data),
        "-U",
        "owner",
        "--auth-local=trust",
        "--auth-host=reject",
        "-E",
        "UTF8",
        "-c",
        "listen_addresses=",
        "-c",
        f"unix_socket_directories=.,{root}",
        "-c",
        "port=5432",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("use PostgreSQL 17")
    with _server(data) as owner:
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE first LOGIN")
            cur.execute("CREATE ROLE second LOGIN")
        owner.install()
        owner.grant("sender", "lab", "submitter")
        for role in ("first", "second"):
            owner.grant(role, "lab", "worker", "ticket@1")
        evidence = _exercise(owner, root / ".s.PGSQL.5432", root / "service.sqlite")
    print("server stopped")
    return evidence


def main() -> None:
    """Exercise worker isolation and verify the keyed provider ledger."""
    _qualify()


if __name__ == "__main__":
    main()
