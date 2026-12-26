"""Drop replies in a private lab. Run python -m tools.durable_wire_cut_drill."""

from __future__ import annotations

import json
import socket
import tempfile
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from selectors import EVENT_READ, DefaultSelector
from time import monotonic, sleep

from maple.durable import Database, DurableError

from .durable_replication_drill import _scalar
from .durable_restore_drill import (
    _PLAN,
    _client,
    _command,
    _dispatch,
    _reconcile,
    _server,
)


def _read(sock: socket.socket, size: int) -> bytes:
    data = bytearray()
    while len(data) < size:
        chunk = sock.recv(size - len(data))
        if not chunk:
            raise RuntimeError("connection ended before the wire cut")
        data.extend(chunk)
    return bytes(data)


def _relay(
    front: socket.socket, back: socket.socket, after_commit: bool
) -> dict[str, str]:
    """Relay one plaintext submission, withholding the selected backend frame."""
    front.settimeout(5)
    back.settimeout(5)
    receipt: dict[str, str] | None = None
    active = False
    with DefaultSelector() as selector:
        selector.register(front, EVENT_READ)
        selector.register(back, EVENT_READ)
        deadline = monotonic() + 8
        while monotonic() < deadline:
            ready = selector.select(deadline - monotonic())
            if not ready:
                break
            if ready[0][0].fileobj is front:
                request = front.recv(65536)
                if not request:
                    raise RuntimeError("client left before the wire cut")
                back.sendall(request)
                continue
            header = _read(back, 5)
            tag = header[:1]
            size = int.from_bytes(header[1:], "big")
            if not 4 <= size <= 65536:
                raise RuntimeError("invalid lab response length")
            body = _read(back, size - 4)
            # The driver first checks schema readiness (boolean), then
            # returns a single text-format JSON column containing the receipt.
            if tag == b"D" and body[6:7] == b"{":
                if (
                    body[:2] != b"\0\1"
                    or int.from_bytes(body[2:6], "big") != len(body) - 6
                ):
                    raise RuntimeError("invalid receipt row")
                row = json.loads(body[6:])
                if (
                    receipt is not None
                    or set(row) != {"run_id", "version", "accepted_at"}
                    or not all(
                        isinstance(value, str) and value for value in row.values()
                    )
                ):
                    raise RuntimeError("unexpected receipt shape")
                receipt = row
            if tag == b"Z" and body == b"T" and receipt is not None:
                # ReadyForQuery in a transaction. Withholding this frame
                # prevents the synchronous driver from issuing COMMIT.
                if not after_commit:
                    return receipt
                active = True
            if tag == b"C" and body == b"COMMIT\0":
                if not active or receipt is None:
                    raise RuntimeError("missing in-flight transaction evidence")
                return receipt
            front.sendall(header + body)
    raise TimeoutError("wire cut deadline expired")


def _proxy(listener: socket.socket, target: str, after_commit: bool) -> dict[str, str]:
    front, _ = listener.accept()
    with front, socket.socket(socket.AF_UNIX) as back:
        back.settimeout(5)
        back.connect(target)
        return _relay(front, back, after_commit)


def _cut(owner: Database, endpoint: Path, *, after_commit: bool) -> dict[str, str]:
    if not owner.unix_sock:
        raise RuntimeError("private socket required")
    with socket.socket(socket.AF_UNIX) as listener, ThreadPoolExecutor(1) as pool:
        listener.settimeout(5)
        listener.bind(str(endpoint))
        listener.listen(1)
        relay = pool.submit(_proxy, listener, owner.unix_sock, after_commit)
        client = _client(replace(owner, unix_sock=str(endpoint)))
        try:
            client.submit("once", "echo", "1", "ticket", _PLAN)
        except DurableError as exc:
            if exc.code != "DATABASE_ERROR":
                raise
        else:
            raise RuntimeError("client received a receipt despite the wire cut")
        return relay.result(timeout=10)


def _exercise(owner: Database, root: Path) -> dict[str, int]:
    aborted = _cut(owner, root / "before", after_commit=False)
    # Wait for backend exit so an invisible open transaction cannot pass.
    deadline = monotonic() + 5
    while _scalar(
        owner, "SELECT count(*) FROM pg_stat_activity WHERE usename='sender'"
    ):
        if monotonic() >= deadline:
            raise TimeoutError("disconnected sender still present")
        sleep(0.05)
    precommit_rows = _scalar(
        owner,
        "SELECT (SELECT count(*) FROM maple_v1.runs) + "
        "(SELECT count(*) FROM maple_v1.tasks) + "
        "(SELECT count(*) FROM maple_v1.events)",
    )
    if precommit_rows != 0:
        raise RuntimeError("uncommitted work survived")
    print("pre-commit cut: DATABASE_ERROR, no runs, tasks or events")

    receipt = _cut(owner, root / "after", after_commit=True)
    rid = receipt["run_id"]
    if rid == aborted["run_id"]:
        raise RuntimeError("rolled-back identity reappeared")
    _reconcile(owner, {"once": receipt})
    client = _client(owner)
    history = client.history(rid)
    if [event["kind"] for event in history] != ["accepted", "queued"]:
        raise RuntimeError("invalid history before replay")
    if client.submit("once", "echo", "1", "ticket", _PLAN) != receipt:
        raise RuntimeError("submission identity changed on replay")
    print("lost COMMIT reply: DATABASE_ERROR, original receipt recovered")
    try:
        client.submit("once", "echo", "1", "changed", _PLAN)
    except DurableError as exc:
        if exc.code != "IDEMPOTENCY_CONFLICT":
            raise
    else:
        raise RuntimeError("conflicting payload accepted")
    _reconcile(owner, {"once": receipt})
    tasks = _scalar(owner, "SELECT count(*) FROM maple_v1.tasks")
    if client.history(rid) != history or tasks != 1:
        raise RuntimeError("duplicate work or history changed")
    _dispatch(owner, "ticket", rid)
    print("same key: unchanged history, conflict refused, one verified result")
    return {"precommit_rows": precommit_rows, "recovered": tasks, "conflicts": 1}


def _qualify() -> dict[str, int]:
    """Use a new Unix-only PostgreSQL 17 cluster and retain the lab for inspection."""
    root = Path(tempfile.mkdtemp(prefix="maple-wire-", dir="/tmp"))
    print(f"private wire lab retained at {root}", flush=True)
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
        evidence = _exercise(owner, root)
    print("server stopped")
    return evidence


def main() -> None:
    """Exercise submission cuts on both sides of commit."""
    _qualify()


if __name__ == "__main__":
    main()
