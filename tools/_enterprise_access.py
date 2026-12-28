"""Exercise Studio's private POSIX directory with disposable synthetic sessions."""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier
from typing import Callable

from tools._studio_directory import Conflict, Directory


def _require(condition: bool) -> None:
    if not condition:
        raise RuntimeError("Unexpected access outcome")


def _race(clients: tuple[Directory, Directory], version: int, role: str) -> int:
    """Two valid writes from the same revision must commit exactly once."""
    start = Barrier(2, timeout=10)

    def downgrade(client: Directory) -> bool:
        start.wait()
        try:
            target = client.change(
                "admin", version, dict(op="access", id=role, access="read")
            )
        except Conflict as exc:
            _require(str(exc) == "Directory changed, refresh and retry")
            return False
        _require(target == role)
        return True

    with ThreadPoolExecutor(2) as workers:
        conflicts = list(workers.map(downgrade, clients)).count(False)
    _require(conflicts == 1)
    return conflicts


def _verify(path: Path) -> dict[str, object]:
    admin = Directory(path, "sample", create=True)
    operator = Directory(path, "sample")
    events: list[tuple[str, str, str]] = []
    refusals = 0

    def refuse(action: Callable[[], object], reason: str) -> None:
        nonlocal refusals
        before = admin.snapshot()
        try:
            action()
        except ValueError as exc:
            _require(type(exc) is ValueError and str(exc) == reason)
        else:
            raise RuntimeError("Expected refusal")
        _require(operator.snapshot() == before)
        refusals += 1

    def seed(op: str, **fields: object) -> str:
        target = admin.change("admin", len(events), dict(op=op, **fields))
        _require(target == fields.get("id", target))
        events.append(("admin", op, target))
        return target

    primary = seed("organization", name="Primary", workspace="primary")
    other = seed("organization", name="Other", workspace="other")
    role = seed("role", org=primary, name="Writer", access="author")
    peer_role = seed("role", org=other, name="Reader", access="read")
    user = seed("user", org=primary, username="sample", active=True)
    peer = seed("user", org=other, username="sample", active=True)
    seed("assign", id=user, operator="synthetic", role=role)
    seed("assign", id=peer, operator="synthetic", role=peer_role)
    version = len(events)

    def login(subject: str = user, workspace: str = "primary") -> str:
        session = operator.open_session(subject, workspace, "synthetic", "author")
        events.append(("operator", "login", subject))
        return session

    first, second, control = login(), login(), login(peer, "other")
    _require(len({first, second, control}) == 3)
    _require(admin.check(first) == admin.check(second) == "author")
    _require(admin.check(control) == "read")
    refuse(lambda: Directory(path, "other"), "Invalid directory or tenant mismatch")
    refuse(lambda: login(user, "other"), "Directory access denied")
    _require(admin.change("admin", version, dict(op="revoke", id=first)) == first)
    events.append(("admin", "revoke", first))
    refuse(lambda: operator.check(first, touch=True), "Session unavailable")
    _require(operator.check(second) == "author" and operator.check(control) == "read")

    conflicts = _race((admin, operator), version, role)
    events.append(("admin", "access_read", role))
    refuse(lambda: operator.check(second), "Session unavailable")
    reduced = login()
    _require(admin.check(reduced) == admin.check(control) == "read")
    suspend = dict(op="active", id=user, active=False)
    _require(admin.change("admin", version + 1, suspend) == user)
    events.append(("admin", "suspend", user))
    refuse(lambda: operator.check(reduced), "Session unavailable")
    refuse(login, "Directory access denied")
    _require(operator.check(control, touch=True) == "read")

    snapshot = operator.snapshot()
    _require(snapshot == admin.snapshot() and snapshot["version"] == version + 2)
    _require([(s["id"], s["user"]) for s in snapshot["sessions"]] == [(control, peer)])
    audit = snapshot["audit"]
    _require(
        [(e["actor"], e["action"], e["target"]) for e in reversed(audit)] == events
    )
    return {
        "logins": sum(e[1] == "login" for e in events),
        "refusals": refusals,
        "stale_conflicts": conflicts,
        "audit_events": len(audit),
        "live_sessions": len(snapshot["sessions"]),
    }


def exercise() -> dict[str, object]:
    """Report aggregate evidence only after removing the private directory."""
    if os.name != "posix":
        raise RuntimeError("Private storage requires POSIX")
    with TemporaryDirectory(dir="/tmp") as root:
        return _verify(Path(root) / "directory.db")


def main() -> int:
    """Run the local drill without exposing identifiers or exception details."""
    try:
        result = exercise()
    except Exception:
        print("Access verification failed", file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
