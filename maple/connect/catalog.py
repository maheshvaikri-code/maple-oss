# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private release index for explicitly reviewed local operations."""

import re
from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Tuple

from .contract import ConnectError, Operation
from .distributed import DistributedConnectorManager, _spec
from .gateway import _NAME, _matches
from .manager import _Access
from .reporting import compatibility
from .resilience import Limits

_RELEASE = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


@dataclass(frozen=True, repr=False)
class ConnectorRelease:
    """Explicitly reviewed binding. Deployment identifies code and destinations."""

    operation: Operation
    version: str
    deployment: str
    allow_custom: bool = False

    def __post_init__(self) -> None:
        _spec(self.operation, self.deployment, self.allow_custom)
        if not _matches(_RELEASE, self.version):
            raise ConnectError("invalid")

    def manifest(self) -> Dict[str, Any]:
        """Describe the contract without handlers or credential aliases."""
        op = self.operation
        return dict(
            operation=op.name,
            version=self.version,
            fields=list(op.fields),
            approval=op.approval,
            credential_required=op.credential is not None,
            compatibility=compatibility(op),
        )


class ConnectorCatalog:
    """Host-only catalog. Search results are safe to detach from the index."""

    def __init__(self, releases: Iterable[ConnectorRelease]):
        self._items: Dict[Tuple[str, str], ConnectorRelease] = {}
        deployments = set()
        for item in releases:
            if type(item) is not ConnectorRelease or len(self._items) >= 4096:
                raise ConnectError("invalid")
            key = (item.operation.name, item.version)
            deployment = (item.operation.name, item.deployment)
            if key in self._items or deployment in deployments:
                raise ConnectError("conflict")
            self._items[key] = item
            deployments.add(deployment)

    def search(self, query: str = "") -> List[Dict[str, Any]]:
        """Return matching manifests sorted by operation and numeric release."""
        if type(query) is not str or len(query) > 128:
            raise ConnectError("invalid")
        return [
            item.manifest()
            for (name, version), item in sorted(
                self._items.items(),
                key=lambda pair: (pair[0][0], tuple(map(int, pair[0][1].split(".")))),
            )
            if query.casefold() in name.casefold()
        ]

    def _get(self, name: str, version: str) -> ConnectorRelease:
        if (
            not _matches(_NAME, name)
            or not _matches(_RELEASE, version)
            or (name, version) not in self._items
        ):
            raise ConnectError("invalid")
        return self._items[name, version]

    def install(
        self,
        worker: DistributedConnectorManager,
        name: str,
        version: str,
        access: _Access,
        *,
        limits: Limits = Limits(),
        lease: float = 60,
        enabled: bool = True,
    ) -> str:
        """Install one pinned version using explicit grants and Phase 8 controls."""
        item = self._get(name, version)
        return worker.install(
            item.operation,
            access,
            deployment=item.deployment,
            limits=limits,
            lease=lease,
            enabled=enabled,
            allow_custom=item.allow_custom,
        )

    def attach(
        self, worker: DistributedConnectorManager, name: str, version: str
    ) -> str:
        """Bind reviewed code on another worker only if the deployment matches."""
        item = self._get(name, version)
        return worker.attach(
            item.operation, deployment=item.deployment, allow_custom=item.allow_custom
        )
