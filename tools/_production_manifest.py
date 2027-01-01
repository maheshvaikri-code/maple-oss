"""Host-owned graph pins. Manifests carry no credentials or executable handlers."""

from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

from maple._http_contract import decode_object
from maple.durable import DurableError
from maple.durable.graph_runtime import Deployment

__all__ = ["Bundle", "load"]
_MAX_BYTES = 4 * 1024 * 1024


@dataclass(frozen=True)
class Bundle:
    """Immutable selection of registered versions for one workspace."""

    tenant: str
    workspace: str
    deployments: tuple[Deployment, ...]

    def select(self, capability: str) -> Deployment:
        """Resolve an exact graph@version or raise UNKNOWN_CAPABILITY."""
        for item in self.deployments:
            if item.capability == capability:
                return item
        raise DurableError("UNKNOWN_CAPABILITY")


def _read(path: Path) -> bytes:
    if os.name != "posix" or not isinstance(path, Path):
        raise ValueError
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK | os.O_NOCTTY)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        if (
            info.st_mode != stat.S_IFREG | 0o600
            or info.st_uid != os.geteuid()
            or info.st_nlink != 1
            or not 0 < info.st_size <= _MAX_BYTES
        ):
            raise ValueError
        data = stream.read(_MAX_BYTES + 1)
        if len(data) != info.st_size:
            raise ValueError
        return data


def load(path: Path) -> Bundle:
    """Read an operator-owned 0600 file or raise INVALID_MANIFEST.

    Supply Studio documents with policy tenant "studio". Deployment binds the
    policy to the workspace before pinning. Keep the directory trusted and
    replace the file atomically when changing versions.
    """
    try:
        obj = decode_object(_read(path))
        if (
            obj.keys() != {"schema", "tenant", "workspace", "deployments"}
            or type(obj["schema"]) is not int
            or obj["schema"] != 1
            or not isinstance(obj["tenant"], str)
            or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", obj["tenant"])
            or not isinstance(obj["deployments"], list)
            or not 1 <= len(obj["deployments"]) <= 64
        ):
            raise ValueError
        items: dict[str, Deployment] = {}
        for entry in obj["deployments"]:
            if not isinstance(entry, dict) or entry.keys() != {
                "version",
                "implementation",
                "document",
            }:
                raise ValueError
            item = Deployment(workspace=obj["workspace"], **entry)
            if item.capability in items:
                raise ValueError
            items[item.capability] = item
        return Bundle(obj["tenant"], obj["workspace"], tuple(items.values()))
    except (OSError, ValueError, DurableError, RecursionError):
        raise DurableError("INVALID_MANIFEST") from None
