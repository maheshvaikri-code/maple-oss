"""Rehearse governance writer loss in an isolated PostgreSQL 17 socket lab."""

from __future__ import annotations

import json
import secrets
import tempfile
from dataclasses import replace
from pathlib import Path
from time import time

from maple.durable import Database
from maple.security._authority import PolicyAuthority
from maple.security._distributed_policy import DistributedPolicy
from maple.security.access_token import Identity
from maple.security.governance import AuditJournal, Grant, Rule

from .durable_replication_drill import _require_sync, _seed
from .durable_reseed_drill import _failover, _streaming_pair
from .durable_restore_drill import _PLAN, _client, _server

_RULE = Rule("reader", "GET", ("v1", "jobs"), "jobs:read", "ops", "internal")
_TTL_SECONDS = 600


def _runtime(db: Database) -> PolicyAuthority:
    return PolicyAuthority(replace(db, user="listener"), tenant="lab")


def _node(authority: PolicyAuthority, journal: AuditJournal) -> DistributedPolicy:
    return DistributedPolicy(
        authority=authority, node="node", journal=journal, review=lambda _: None
    )


def _check(policy: DistributedPolicy, actor: Identity, *, allowed: bool) -> None:
    if (
        policy.authorize(actor, _RULE.method, _RULE.path, _RULE.scope, record=True)
        is not allowed
    ):
        raise RuntimeError("unexpected authorization during recovery")


def _counts(owner: PolicyAuthority, expected: int) -> dict[str, int]:
    report = owner.report()
    if report != {"node": {"allowed": expected, "denied": expected}}:
        raise RuntimeError("decision continuity failed")
    return report["node"]


def _drill(root: Path) -> dict[str, object]:
    primary, standby = root / "primary", root / "standby"
    _seed(primary, standby)
    with _server(primary) as source, _server(standby) as peer:
        _require_sync(source)
        with source._transaction() as cur:
            cur.execute("CREATE ROLE listener LOGIN")
        owner = PolicyAuthority(source, tenant="lab")
        owner.install(retention_seconds=_TTL_SECONDS)
        owner.grant_runtime("listener")
        expires = int(time()) + _TTL_SECONDS
        former = Identity("lab", "former", "cli", "session", ("jobs:read",), expires)
        retained = replace(former, subject="retained")
        grant = Grant("former", "cli", "reader", "ops", "internal", expires)
        remaining = (replace(grant, subject="retained"),)
        journal = AuditJournal(
            root / "audit",
            tenant="lab",
            key=secrets.token_bytes(32),
            retention_seconds=_TTL_SECONDS,
        )
        old = _node(_runtime(source), journal)
        initial = owner.publish(
            expected_version=0, grants=(grant, *remaining), rules=(_RULE,)
        )
        _check(old, former, allowed=True)
        version = owner.publish(
            expected_version=initial, grants=remaining, rules=(_RULE,)
        )
        _check(old, former, allowed=False)
        _counts(owner, 1)

        # The existing promotion gate requires a durable receipt at the cutover.
        first = _client(source).submit("first", "echo", "1", "first", _PLAN)
        target = _streaming_pair(source, peer)
        _failover(primary, standby, peer, target, {"first": first})
        _check(old, retained, allowed=False)

        promoted = PolicyAuthority(peer, tenant="lab")
        runtime = _runtime(peer)
        if runtime.current() != (version, remaining, (_RULE,)):
            raise RuntimeError("policy continuity failed")
        recovered = _counts(promoted, 1)
        if runtime.acknowledge(version=initial, node="node", allowed=True):
            raise RuntimeError("stale acknowledgement accepted")
        _counts(promoted, 1)
        current = _node(runtime, journal)
        _check(current, former, allowed=False)
        _check(current, retained, allowed=True)
        return {
            "version": version,
            "grants": len(remaining),
            "writer_loss_denied": True,
            "stale_ack_refused": True,
            "recovered": recovered,
            "resumed": _counts(promoted, 2),
        }


def main() -> None:
    """Emit aggregate evidence only after both disposable servers are stopped."""
    with tempfile.TemporaryDirectory(prefix="maple-policy-", dir="/tmp") as directory:
        result = _drill(Path(directory))
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
