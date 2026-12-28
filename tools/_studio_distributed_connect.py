"""Passive Studio view of a workspace's distributed Connect control store."""

from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from maple.connect import CredentialStore, DistributedConnectorManager

_MAX_ROWS = 128


@dataclass(frozen=True, repr=False)
class Distributed:
    """Host dedicates the manager's tenant partition and alias map to one workspace."""

    tenant: str
    workspace: str
    manager: DistributedConnectorManager
    credentials: CredentialStore | None = None
    aliases: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if (
            type(self.manager) is not DistributedConnectorManager
            or self.manager._tenant != self.tenant
            or not self.workspace
            or (
                self.credentials is not None
                and type(self.credentials) is not CredentialStore
            )
        ):
            raise ValueError("Invalid distributed connector binding")
        object.__setattr__(self, "aliases", MappingProxyType(dict(self.aliases)))

    def _status(self, operation: str) -> dict[str, object] | None:
        if self.credentials is None or operation not in self.aliases:
            return None
        status = self.credentials.status(self.tenant, self.aliases[operation])
        expiry = status["expires_at"]
        return {
            "kind": status["kind"],
            "refreshing": status["refreshing"],
            "expires_at": (
                expiry
                if isinstance(expiry, (float, int)) and expiry <= 8.64e12
                else None
            ),
        }

    def report(self, tenant: str, workspace: str) -> dict[str, Any]:
        if (tenant, workspace) != (
            self.tenant,
            self.workspace,
        ) or self.manager._tenant != tenant:
            raise ValueError("Distributed connector scope mismatch")
        rows = self.manager.report()["operations"]
        operations = [
            {
                "operation": row["operation"],
                "enabled": row["enabled"],
                "attached": row["attached"],
                "revision": row["revision"] if row["revision"] < 2**53 else None,
                "actors": row["actors"],
                "condition": row["health"]["condition"],
                "circuit": row["health"]["state"],
                "in_flight": row["health"]["in_flight"],
                "credential": self._status(row["operation"]),
            }
            for row in rows[:_MAX_ROWS]
        ]
        return {
            "operations": operations,
            "truncated": len(rows) > _MAX_ROWS,
            "lab": False,
        }
