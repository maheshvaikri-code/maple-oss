# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Single-writer, cross-instance weighted admission."""

from __future__ import annotations

from typing import Any

from ..connect.contract import ConnectError
from ..connect.control_store import PostgresControlStore
from .quota import Budget, QuotaError, _label


class SharedQuota(Budget):
    """Explicitly initialize a dedicated, persistent PostgreSQL policy."""

    def __init__(
        self,
        store: PostgresControlStore,
        deployment: str,
        limits: dict[str, int],
        window_seconds: int = 60,
    ):
        super().__init__(limits, window_seconds)
        if not isinstance(store, PostgresControlStore) or not _label(deployment):
            raise ValueError("invalid authority")
        self._store = store
        self._namespace = "maple.ops/" + deployment

    def initialize(self) -> None:
        """Run under the provisioning identity before accepting traffic."""
        self._transaction({}, 0)

    def _transaction(self, scopes: dict[str, str], cost: int) -> int:
        def update(
            row: dict[str, Any] | None, clock: float
        ) -> tuple[dict[str, Any], int]:
            now = int(clock)
            if row is None and not cost:
                row = dict(policy=self._policy, seen=now, usage={})
            if (
                not row
                or set(row) != {"policy", "seen", "usage"}
                or row["policy"] != self._policy
                or type(row["seen"]) is not int
                or not 0 <= row["seen"] <= now
                or type(row["usage"]) is not dict
                or len(row["usage"]) > 4096
            ):
                raise ConnectError("control_unavailable")
            used = row["usage"]
            # Validate the entire authority, even when expiring the window.
            for stored, balance in used.items():
                scope, _, identity = stored.partition("/")
                if (
                    scope not in self._limits
                    or not _label(identity)
                    or type(balance) is not int
                    or not 1 <= balance <= self._limits[scope]
                ):
                    raise ConnectError("control_unavailable")
            if row["seen"] // self._window != now // self._window:
                used = row["usage"] = {}
            row["seen"] = now
            charges = {}
            for name, label in scopes.items():
                key = name + "/" + label
                spent = used.get(key, 0)
                if spent + cost > self._limits[name]:
                    return row, self._window - now % self._window
                charges[key] = spent + cost
            if len(used.keys() | charges.keys()) > 4096:
                return row, self._window - now % self._window
            used.update(charges)
            return row, 0

        try:
            return self._store.transact(self._namespace, "quota", update)
        except ConnectError:
            raise QuotaError("shared quota unavailable") from None
