# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read-only workplace metadata operations behind the host-owned gateway."""

from typing import Dict, List, Mapping, Optional

from ..contract import Operation
from ..devops import _inventory, _reader
from ..devops.profile import Data, Parts, Profile
from . import collaboration, hr, itsm, productivity

__all__ = ["workplace_inventory", "workplace_reader"]

_GROUPS = {
    "productivity": productivity.PROFILES,
    "collaboration": collaboration.PROFILES,
    "hr": hr.PROFILES,
    "itsm": itsm.PROFILES,
}
_PROFILES: Dict[str, Profile] = {
    name: profile for group in _GROUPS.values() for name, profile in group.items()
}


def workplace_inventory(query: str = "") -> List[Data]:
    """Search the offline workplace catalog without granting access."""
    return _inventory(_GROUPS, query)


def workplace_reader(
    provider: str,
    resources: Mapping[str, Parts],
    *,
    host: Optional[str] = None,
    credential: Optional[str] = None,
) -> Operation:
    """Bind aliases to approved targets in workplace_inventory parameter order.

    Supply host only for configurable endpoints. The credential is a resolver
    alias, never a raw token. Install the resulting operation behind Gateway.
    """
    return _reader(_PROFILES, provider, resources, host, credential)
