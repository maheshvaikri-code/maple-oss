"""Run python -m tools.durable_rolling_drill in a Git checkout with PostgreSQL 17."""

from __future__ import annotations

import os
import select
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from pathlib import Path
from threading import Event
from time import monotonic, perf_counter_ns, sleep

from maple.durable import Database, DurableClient, Registry, db, pool, worker

from .durable_restore_drill import _PLAN, _client, _command, _reconcile, _server
from .durable_rollback_drill import _check_history

_ROOT = Path(__file__).resolve().parents[1]
_BASE = "7783d26de0cd3257d7e6c7c3f82d961260773118"
_TIMEOUT = 15


def _serve() -> None:
    """Child only. Closing the parent's pipe drains this pool even on parent exit."""
    lab = Path.cwd()
    name = sys.argv[1]
    if (
        lab.parent != Path("/tmp").resolve()
        or not lab.name.startswith("maple-rolling-")
        or lab.stat().st_uid != os.getuid()
        or lab.stat().st_mode & 0o077
        or (lab / "data").resolve() != lab / "data"
        or name not in {"original", "candidate", "rollback"}
    ):
        raise RuntimeError("expected private rolling lab")
    source = _ROOT if name == "candidate" else lab / "base"
    for module in (db, pool, worker):
        expected = source / (module.__name__.replace(".", "/") + ".py")
        if not module.__file__ or Path(module.__file__).resolve() != expected:
            raise RuntimeError("unexpected worker source")
    sock = lab / "data/.s.PGSQL.5432"
    runner = Database("runner", "postgres", unix_sock=str(sock))
    stop = Event()
    with ThreadPoolExecutor(1) as executor:
        serving = executor.submit(
            pool.run_pool,
            runner,
            "lab",
            name,
            "echo",
            "1",
            {"echo": lambda payload, prior, key: payload},
            size=1,
            stop=stop,
            idle_seconds=0.05,
            **({"connection_limit": 1} if name == "candidate" else {}),
        )
        try:
            deadline = monotonic() + 90
            while not serving.done() and not select.select([sys.stdin], [], [], 0.1)[0]:
                if monotonic() > deadline:
                    raise TimeoutError("worker lifetime exceeded")
        finally:
            stop.set()
        serving.result(timeout=_TIMEOUT)


def _drain(child: subprocess.Popen[bytes]) -> None:
    try:
        exited = child.poll() is not None
        if child.stdin is not None:
            child.stdin.close()
        if exited or child.stdin is None:
            raise RuntimeError("worker exited before drain")
        if child.wait(timeout=_TIMEOUT):
            raise RuntimeError("worker drain failed")
    finally:
        if child.poll() is None:
            child.kill()
            child.wait(timeout=_TIMEOUT)


def _ready(registry: Registry, expected: set[str], joining: str = "") -> None:
    deadline = monotonic() + _TIMEOUT
    while True:
        live = {str(row["agent_id"]) for row in registry.discover("echo@1")}
        if live == expected:
            return
        if not joining or live != expected - {joining}:
            raise RuntimeError("worker registration mismatch")
        if monotonic() >= deadline:
            raise TimeoutError("worker registration overdue")
        sleep(0.02)


def _verify(
    client: DurableClient, key: str, receipt: dict[str, str], owners: set[str]
) -> None:
    rid = receipt["run_id"]
    events = client.history(rid)
    _check_history(events, [])
    if events[2]["agent_id"] not in owners or events[2]["generation"] != 1:
        raise RuntimeError("unexpected serving worker")
    if client.result(rid) != {"echo": key}:
        raise RuntimeError("probe result changed")
    if client.submit(key, "echo", "1", key, _PLAN) != receipt:
        raise RuntimeError("probe receipt changed")


def _exercise(owner: Database, lab: Path) -> dict[str, int]:
    client = _client(owner)
    registry = Registry(client.db, "lab")
    live: dict[str, subprocess.Popen[bytes]] = {}
    receipts: dict[str, dict[str, str]] = {}
    claims: dict[str, set[str]] = {}
    elapsed = []

    def check() -> None:
        _ready(registry, set(live))
        if any(child.poll() is not None for child in live.values()):
            raise RuntimeError("registered worker exited")

    def join(name: str) -> None:
        source = _ROOT if name == "candidate" else lab / "base"
        agent = name + "-1"
        live[agent] = subprocess.Popen(
            [
                sys.executable,
                "-c",
                "from tools.durable_rolling_drill import _serve; _serve()",
                name,
            ],
            cwd=lab,
            stdin=subprocess.PIPE,
            env={"PYTHONPATH": os.pathsep.join(map(str, (source, _ROOT)))},
        )
        _ready(registry, set(live), agent)

    def probe(key: str, retiring: str = "") -> None:
        check()
        start = perf_counter_ns()
        receipt = client.submit(key, "echo", "1", key, _PLAN)
        claims[key] = set(live)
        if retiring:
            _drain(live.pop(retiring))
            check()
        while client.status(receipt["run_id"])["state"] in {"queued", "running"}:
            check()
            if perf_counter_ns() - start >= _TIMEOUT * 10**9:
                raise TimeoutError("probe did not complete")
            sleep(0.02)
        _verify(client, key, receipt, claims[key])
        duration = perf_counter_ns() - start
        if not 0 < duration <= _TIMEOUT * 10**9:
            raise TimeoutError("probe exceeded deadline")
        elapsed.append(duration)
        receipts[key] = receipt
        check()

    overlaps = 0
    try:
        join("original")
        probe("before")
        for name, retiring in (
            ("candidate", "original-1"),
            ("rollback", "candidate-1"),
        ):
            join(name)
            probe(name + "-overlap")
            overlaps += 1
            probe(name + "-cutover", retiring)
            probe(name + "-alone")
            for key, receipt in receipts.items():
                _verify(client, key, receipt, claims[key])
            _reconcile(owner, dict(receipts))
    finally:
        with ExitStack() as cleanup:
            for child in live.values():
                cleanup.callback(_drain, child)
    _ready(registry, set())
    return dict(
        probes=len(claims),
        completed=len(receipts),
        overlaps=overlaps,
        worst_probe_ns=max(elapsed),
    )


def _qualify() -> dict[str, int]:
    lab = Path(tempfile.mkdtemp(prefix="maple-rolling-", dir="/tmp")).resolve()
    base = lab / "base"
    base.mkdir()
    archive = lab / "base.tar"
    _command("git", "-C", str(_ROOT), "archive", "-o", str(archive), _BASE, "maple")
    _command("tar", "-xf", str(archive), "-C", str(base))
    if (base / "maple/durable/pool.py").read_bytes() == (
        _ROOT / "maple/durable/pool.py"
    ).read_bytes():
        raise RuntimeError("worker revisions must differ")
    data = lab / "data"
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
        "unix_socket_directories=.",
        "-c",
        "port=5432",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("use PostgreSQL 17")
    with _server(data) as owner:
        with owner._transaction() as cur:
            cur.execute("CREATE ROLE sender LOGIN")
            cur.execute("CREATE ROLE runner LOGIN")
        owner.install()
        owner.grant("sender", "lab", "submitter")
        owner.grant("runner", "lab", "worker", "echo@1")
        owner.define("lab", "echo", "1", _PLAN)
        evidence = _exercise(owner, lab)
    return evidence


if __name__ == "__main__":
    print(_qualify())
