"""One-shot native identity failover and offline recovery on disposable PG 17."""

from __future__ import annotations

import json
import re
import secrets
import tempfile
from contextlib import closing
from dataclasses import dataclass, replace
from pathlib import Path

from maple.durable import Database
from maple.durable._failover import Controller, Position
from tools._studio_auth import create_local
from tools._studio_custody import Custody
from tools._studio_evidence import (
    archive,
    reset_recovery,
    verify_archive,
    verify_history,
)
from tools.durable_failover_drill import _Lab, _pid, _position, _refusal
from tools.durable_replication_drill import _require_sync, _seed
from tools.durable_reseed_drill import _streaming_pair
from tools.durable_restore_drill import (
    _PLAN,
    _client,
    _manifest,
    _server,
    _verified_server,
)


@dataclass(frozen=True)
class _IdentityPair(_Lab):
    session: str
    tenant: str
    key_id: str

    def _check(self, node: Database) -> None:
        # A hot standby cannot take the directory's normal state row lock.
        with replace(node, database="identity_lab")._transaction() as cur:
            cur.execute(
                """SELECT s.tenant,s.key_id,x.closed,
                        (SELECT action FROM maple_identity.audit ORDER BY rowid DESC LIMIT 1),
                        (SELECT target FROM maple_identity.audit ORDER BY rowid DESC LIMIT 1)
                        FROM maple_identity.state s CROSS JOIN maple_identity.sessions x
                        WHERE x.id=%s""",
                (self.session,),
            )
            if [tuple(r) for r in cur.fetchall()] != [
                (self.tenant, self.key_id, 1, "revoke", self.session)
            ]:
                raise RuntimeError("Identity evidence mismatch")

    def current(self) -> Position:
        self._check(self.source)
        return super().current()

    def replay(self) -> Position:
        position = super().replay()
        self._check(self.candidate)
        return position

    def verify(self) -> bool:
        self._check(self.candidate)
        return super().verify()


def _store(
    root: Path, name: str, owner: Database, key: str, *, create: bool = False
) -> Custody:
    path = root / (name + ".json")
    path.touch(mode=0o600, exist_ok=False)
    path.write_text(
        json.dumps(
            dict(
                user=owner.user,
                database="identity_lab",
                unix_sock=owner.unix_sock,
                key=key,
            )
        )
    )
    return Custody(path, "lab", create=create)


def _prepare(store: Custody) -> str:
    admins = []
    for actor in ("alice", "bob"):
        settings = create_local(actor, secrets.token_hex(16), secrets.token_bytes(20))
        store.register("admin:" + actor, settings)
        admin = Custody(store.path, "lab")
        admin.bind_admin("admin:" + actor, settings)
        admins.append(admin)
    a, b = admins
    org = a.change(
        "admin:alice", 0, dict(op="organization", name="Lab", workspace="ops")
    )
    user = store.change(
        "scim", 1, dict(op="user", org=org, username="writer", active=True)
    )
    role = a.change(
        "admin:alice", 2, dict(op="role", org=org, name="Author", access="author")
    )
    ticket = a.change(
        "admin:alice", 3, dict(op="assign", id=user, operator="writer", role=role)
    )
    b.change("admin:bob", 3, dict(op="approve", id=ticket))
    expired = store.change(
        "scim", 4, dict(op="user", org=org, username="old", active=False)
    )
    store.change("scim", 5, dict(op="retire", id=expired))
    # Age just the synthetic retirement to exercise the retention cutoff.
    with store._cursor(write=True) as cur:
        cur.execute(
            "UPDATE audit SET at=at-172800 WHERE action='retire' AND target=%s",
            (expired,),
        )
    if store.prune(1) != (1, 0, 0):
        raise RuntimeError("Retention failed")
    a.change("admin:alice", 7, dict(op="access", id=role, access="read"))
    store.open_session(user, "ops", "writer", "author")
    sid = store.open_session(user, "ops", "writer", "author")
    a.change("admin:alice", 7, dict(op="revoke", id=sid))
    return sid


def qualify() -> None:
    with tempfile.TemporaryDirectory(prefix="id16-") as tmp:
        root = Path(tmp).absolute()
        if len(str(root)) > 76 or not re.fullmatch(r"/[A-Za-z0-9_./-]+", str(root)):
            raise ValueError(
                "Use a short private temporary path without special characters"
            )
        primary, standby = root / "primary", root / "standby"
        _seed(primary, standby)
        key = secrets.token_hex(32)
        with _server(primary) as source, _server(standby) as peer:
            _require_sync(source)
            with closing(source.connect()) as conn, closing(conn.cursor()) as cur:
                conn.autocommit = True
                cur.execute("CREATE DATABASE identity_lab")
            receipt = _client(source).submit("identity", "echo", "1", "identity", _PLAN)
            store = _store(root, "before", source, key, create=True)
            sid = _prepare(store)
            witness = archive(store, root / "audit")
            target = _streaming_pair(source, peer)
            pair = _IdentityPair(
                root,
                source,
                peer,
                _pid(primary),
                _pid(standby),
                target,
                {"identity": receipt},
                sid,
                "lab",
                store._key_id,
            )
            token = secrets.token_hex(16)
            controller = Controller(
                root, token, _position(target), (receipt["run_id"],)
            )
            controller.run(token, pair)
            _refusal(controller, token, pair, "AUTHORIZATION_CONSUMED")
            promoted = _store(root, "after", peer, key)
            verify_history(promoted, witness)
            try:
                promoted.check(sid)
            except ValueError as exc:
                if str(exc) != "Session unavailable":
                    raise
            else:
                raise RuntimeError("Revoked session accepted")
            snapshot = promoted.snapshot()
            if (
                len(snapshot["users"]) != 1
                or len(snapshot["sessions"]) != 1
                or len(snapshot["approvals"]) != 1
            ):
                raise RuntimeError("Unexpected promotion state")
            print(
                "Writer fenced. WAL, receipt, history and session revocation verified after promotion."
            )
        expected = _manifest(standby)
        verify_archive(store.path, "lab", root / "audit", witness)
        with _verified_server(standby, root / "restored", expected) as recovered:
            copy = _store(root, "recovered", recovered, key)
            reset_recovery(copy, witness)
            state = copy.snapshot()
            with copy._cursor() as cur:
                cur.execute("SELECT count(*) FROM administrators WHERE NOT revoked")
                enabled = cur.fetchone()[0]
            if (
                enabled
                or state["sessions"]
                or state["approvals"]
                or len(state["users"]) != 1
                or state["users"][0]["role"]
                or state["users"][0]["username"] != "writer"
            ):
                raise RuntimeError("Unsafe recovery state")
            print(
                "Cold copy verified. Retired alias absent. Administrators, grants, sessions and proposals cleared."
            )


if __name__ == "__main__":
    qualify()
