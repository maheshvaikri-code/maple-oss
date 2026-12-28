"""Read-only Studio projection of a dedicated workspace ConnectorManager."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from maple.connect import ConnectorManager, Operation

_MAX_ROWS = 128
_LIMITS = ("calls", "window", "concurrency", "failures", "cooldown")


@dataclass(frozen=True, repr=False)
class Installed:
    """The host must dedicate this tenant-scoped manager to one workspace."""

    tenant: str
    workspace: str
    manager: ConnectorManager
    lab: bool = False

    def __post_init__(self) -> None:
        if (
            type(self.manager) is not ConnectorManager
            or self.manager._tenant != self.tenant
            or not self.workspace
        ):
            raise ValueError("Invalid connector binding")

    def report(self, tenant: str, workspace: str) -> dict[str, Any]:
        if (tenant, workspace) != (self.tenant, self.workspace) or (
            self.manager._tenant != tenant
        ):
            raise ValueError("Connector scope mismatch")
        snapshot = self.manager.report()
        rows = snapshot["operations"]
        operations = []
        for row in rows[:_MAX_ROWS]:
            # Connect accepts arbitrary positive integer limits. Do not round
            # them in the browser or try to encode unbounded integers.
            limits = {}
            for key in _LIMITS:
                value = row["limits"][key]
                limits[key] = value if value <= 2**53 - 1 else None
            operations.append(
                {
                    "operation": row["operation"],
                    "enabled": row["enabled"],
                    "actors": row["actors"],
                    "compatibility": row["compatibility"],
                    "limits": limits,
                    "condition": row["health"]["condition"],
                    "circuit": row["health"]["state"],
                }
            )
        return {
            "revision": snapshot["revision"],
            "operations": operations,
            "truncated": len(rows) > _MAX_ROWS,
            "lab": self.lab,
        }


def lab_installation(tenant: str, workspace: str) -> Installed:
    """Use synthetic in-memory lookups without any file or network access."""
    manager = ConnectorManager(tenant, audit=lambda *_: None)
    for name, enabled in (("catalog.lookup", True), ("inventory.lookup", False)):
        operation = Operation(
            name,
            "Synthetic lookup",
            ("id",),
            lambda args, _: {"id": args["id"]},
            approval=False,
        )
        manager.install(operation, {"demo": {"id": ["sample"]}}, enabled=enabled)
    return Installed(tenant, workspace, manager, lab=True)
