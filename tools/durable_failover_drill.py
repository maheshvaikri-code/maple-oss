"""One-shot, controller-fenced PostgreSQL 17 promotion in a private Unix lab."""

from __future__ import annotations

import os
import secrets
import tempfile
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns

from maple.durable import Database, DurableError
from maple.durable._failover import Controller, Position, sync_directory

from .durable_replication_drill import _require_sync, _seed
from .durable_reseed_drill import (
    _ancestry,
    _replay,
    _reseed,
    _streaming_pair,
    _Watermark,
    _watermark,
)
from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


def _position(wal: _Watermark) -> Position:
    return Position(wal.cluster, wal.timeline, wal.position)


def _pid(data: Path) -> int:
    pid = int((data / "postmaster.pid").read_text().splitlines()[0])
    if pid <= 1:
        raise RuntimeError("invalid postmaster identity")
    return pid


@dataclass(frozen=True)
class _Lab:
    root: Path
    source: Database
    candidate: Database
    writer_pid: int
    candidate_pid: int
    target: _Watermark
    receipts: dict[str, object]

    def current(self) -> Position:
        _reconcile(self.source, self.receipts)
        return _position(_streaming_pair(self.source, self.candidate))

    def fence(self) -> None:
        primary = self.root / "primary"
        if _pid(primary) != self.writer_pid:
            raise RuntimeError("unexpected writer")
        _command("pg_ctl", "-D", str(primary), "-w", "-m", "immediate", "stop")
        if not self._stopped():
            raise RuntimeError("writer stop unconfirmed")
        # Keep the old control file outside PGDATA. Even a normal restart
        # command cannot reopen this timeline after the controller exits.
        control = primary / "global" / "pg_control"
        control.rename(self.root / "quarantined-control")
        sync_directory(self.root)
        sync_directory(control.parent)

    def _stopped(self) -> bool:
        primary = self.root / "primary"
        try:
            os.kill(self.writer_pid, 0)
        except ProcessLookupError:
            return (
                not (primary / "postmaster.pid").exists()
                and not (primary / ".s.PGSQL.5432").exists()
            )
        return False

    def held(self) -> bool:
        # This process is the sole dispatcher. The first worker closed before fencing.
        return (
            self._stopped()
            and (self.root / "quarantined-control").is_file()
            and not (self.root / "primary/global/pg_control").exists()
            and _pid(self.root / "standby") == self.candidate_pid
        )

    def replay(self) -> Position:
        _replay(self.candidate, self.target)
        _reconcile(self.candidate, self.receipts)
        return _position(_watermark(self.candidate, standby=True))

    def promote(self) -> None:
        _command("pg_ctl", "-D", str(self.root / "standby"), "-w", "promote")

    def verify(self) -> bool:
        with self.candidate._transaction() as cur:
            cur.execute("CHECKPOINT")
        current = _watermark(self.candidate)
        _ancestry(self.root / "standby", self.target, current)
        _reconcile(self.candidate, self.receipts)
        return True


def _refusal(controller: Controller, request: str, pair: _Lab, expected: str) -> str:
    try:
        controller.run(request, pair)
    except DurableError as exc:
        if exc.code != expected:
            raise
        print(f"refused {exc.code}")
        return exc.code
    else:
        raise RuntimeError("unexpected authorization")


def _check_work(
    node: Database,
    receipts: dict[str, object],
    completed_id: str,
    queued_id: str,
    *,
    dispatched: bool,
) -> None:
    _reconcile(node, receipts)
    client = _client(node)
    if client.result(completed_id) != {"echo": "completed"}:
        raise RuntimeError("completed result mismatch")
    if dispatched:
        if client.result(queued_id) != {"echo": "queued"}:
            raise RuntimeError("recovered result mismatch")
    elif client.status(queued_id)["state"] != "queued":
        raise RuntimeError("queued state mismatch before dispatch")


def _qualify() -> dict[str, int]:
    root = Path(tempfile.mkdtemp(prefix="maple-failover-", dir="/tmp"))
    print(f"private failover lab retained at {root}", flush=True)
    primary, standby, fresh = root / "primary", root / "standby", root / "fresh"
    _seed(primary, standby)
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        client = _client(source)
        completed = client.submit("completed", "echo", "1", "completed", _PLAN)
        _dispatch(source, "completed", completed["run_id"])
        queued = client.submit("queued", "echo", "1", "queued", _PLAN)
        receipts: dict[str, object] = {"completed": completed, "queued": queued}
        run_ids = (completed["run_id"], queued["run_id"])
        target = _streaming_pair(source, peer)
        pair = _Lab(root, source, peer, _pid(primary), _pid(standby), target, receipts)
        token = secrets.token_hex(16)
        controller = Controller(root, token, _position(target), run_ids)
        stale = "0" * 32 if token != "0" * 32 else "1" * 32
        refusals = {_refusal(controller, stale, pair, "STALE_REQUEST")}
        start = perf_counter_ns()
        controller.run(token, pair)
        refusals.add(_refusal(controller, token, pair, "AUTHORIZATION_CONSUMED"))

    _reseed(standby, fresh)
    with _server(standby) as leader, _server(fresh) as follower:
        current = _streaming_pair(leader, follower)
        _ancestry(standby, target, current)
        _replay(follower, current)
        for node in (leader, follower):
            _check_work(node, receipts, *run_ids, dispatched=False)
        _dispatch(leader, "queued", queued["run_id"])
        _replay(follower, _streaming_pair(leader, follower))
        for node in (leader, follower):
            _check_work(node, receipts, *run_ids, dispatched=True)
        recovery_ns = perf_counter_ns() - start

    return {
        "recovery_ns": recovery_ns,
        "acknowledged": len(receipts),
        "recovered": len(run_ids),
        "replicas": 1,
        "refusals": len(refusals),
    }


def main() -> None:
    facts = _qualify()
    print(
        f"writer excluded, synchronous replacement verified in "
        f"{facts['recovery_ns'] / 1e9:.3f}s, "
        f"{facts['recovered']}/{facts['acknowledged']} results on both nodes, "
        "all servers stopped"
    )


if __name__ == "__main__":
    main()
