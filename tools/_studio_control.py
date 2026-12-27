"""Private managed Studio fleet. All cluster selection is server-side."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from maple._http_contract import decode_object
from tools._studio_control_metrics import analytics, project, validate_rules
from tools._studio_control_store import Store
from tools._studio_dispatch import Queue
from tools._studio_identity import Admin, Identity
from tools._studio_lifecycle import Life
from tools._studio_pg_scheduler import PgLedger


def _now() -> int:
    return int(time.time() * 1000)


def fleet(
    path: Path, tenant: str, workspace: str, raw: str, kind: str, profile: Path
) -> tuple[Store, dict]:
    """Use identical roster binding for managed views and offline reporting."""
    if len(raw) > 8192 or not profile.is_file():
        raise ValueError("Expected bounded rule map and directory profile")
    rules = decode_object(raw.encode(), max_depth=2)
    for thresholds in rules.values():
        validate_rules(thresholds)
    binding = json.dumps(
        [kind, str(profile.resolve(strict=True)), rules], sort_keys=True
    )
    return (
        Store(
            path,
            tenant,
            workspace,
            sorted(rules),
            scope=hashlib.sha256(binding.encode()).hexdigest(),
        ),
        rules,
    )


class Control:
    """Immutable configuration with transactional sample and decision storage."""

    def __init__(self, path: Path, cluster: str, raw: str, identity: Identity) -> None:
        directory = identity.directory
        source = identity.source
        if (
            not directory
            or not identity.member
            or isinstance(source, Admin)
            or len(raw) > 8192
        ):
            raise ValueError(
                "Expected managed operator and bounded fleet configuration"
            )
        rules = decode_object(raw.encode(), max_depth=2)
        if cluster not in rules:
            raise ValueError("Unknown local cluster")
        self._store, self._rules = fleet(
            path,
            source._tenant,
            source._workspace,
            raw,
            type(directory).__name__,
            directory.path,
        )
        self.queue: Queue | None = None
        self.scheduler: PgLedger | None = None
        self.lifecycle: Life | None = None
        self.background = False
        self.identity = identity
        self._local = cluster

    def collect(self, sample: dict) -> None:
        point, signals = project(sample, self._rules[self._local])
        self._store.record(self._local, point, signals, _now())

    def report(self, access: str) -> dict:
        state = self._store.read(_now())
        if self.lifecycle:
            state["lifecycle"] = self.lifecycle.report()
        if self.scheduler:
            state["scheduler"] = self.scheduler.report()
        if self.queue:
            state["delivery"] = self.queue.report(self._local, _now)
        for row in state["clusters"]:
            points = row.pop("points")
            rules = self._rules[row["name"]]
            row.update(
                rules=rules,
                latest=points[-1] if points else None,
                metrics=analytics(points, rules, state["at"]),
            )
        return dict(
            state, local=self._local, role="reader" if access == "read" else access
        )

    def decide(self, access: str, body: dict) -> None:
        if access != self.identity.source.role:
            raise ValueError("Role mismatch")
        if body["op"].startswith("life_"):
            if not self.lifecycle or not self.identity.member:
                raise ValueError("No managed lifecycle pool")
            self.lifecycle.command(access, self.identity.member, body)
        elif body["op"] in ("pool_request", "pool_approve", "pool_reject"):
            if not self.scheduler or not self.identity.member:
                raise ValueError("No managed scheduler")
            self.scheduler.command(access, self.identity.member, body)
        elif body["op"] in ("requeue", "allow", "deny"):
            if not self.queue:
                raise ValueError("No delivery queue")
            self.queue.command(self._local, access, self.identity.member, body, _now)
        else:
            self._store.command(self._local, access, self.identity.member, body, _now())
