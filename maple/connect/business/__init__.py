# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read-only business metadata operations behind the host-owned gateway."""

from typing import Dict, List, Mapping, Optional

from ..contract import Operation
from ..devops import _inventory, _reader
from ..devops.profile import Data, Parts, Profile
from . import crm, erp, finance

__all__ = ["business_inventory", "business_reader"]

_GROUPS = {"crm": crm.PROFILES, "erp": erp.PROFILES, "finance": finance.PROFILES}
_PROFILES: Dict[str, Profile] = {
    name: profile for group in _GROUPS.values() for name, profile in group.items()
}


def business_inventory(query: str = "") -> List[Data]:
    """Search the offline CRM, ERP and finance catalog without granting access."""
    return _inventory(_GROUPS, query)


def business_reader(
    provider: str,
    resources: Mapping[str, Parts],
    *,
    host: Optional[str] = None,
    credential: Optional[str] = None,
) -> Operation:
    """Bind aliases to approved targets in business_inventory parameter order.

    Supply host only for configurable endpoints. The credential is a resolver
    alias, never a raw token. Install the resulting operation behind Gateway.
    """
    return _reader(_PROFILES, provider, resources, host, credential)
