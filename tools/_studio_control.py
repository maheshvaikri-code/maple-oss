"""Private managed Studio fleet. All cluster selection is server-side."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from maple._http_contract import decode_object
from tools._studio_control_metrics import analytics, project, validate_rules
from tools._studio_control_store import Store
from tools._studio_identity import Admin, Identity


def _now() -> int:
    return int(time.time() * 1000)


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
        for thresholds in rules.values():
            validate_rules(thresholds)
        binding = json.dumps(
            [type(directory).__name__, str(directory.path.resolve(strict=True)), rules],
            sort_keys=True,
        )
        self._store = Store(
            path,
            source._tenant,
            source._workspace,
            sorted(rules),
            scope=hashlib.sha256(binding.encode()).hexdigest(),
        )
        self.identity = identity
        self._local = cluster
        self._rules = rules

    def collect(self, sample: dict) -> None:
        point, signals = project(sample, self._rules[self._local])
        self._store.record(self._local, point, signals, _now())

    def report(self, access: str) -> dict:
        state = self._store.read(_now())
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
        self._store.command(self._local, access, self.identity.member, body, _now())
