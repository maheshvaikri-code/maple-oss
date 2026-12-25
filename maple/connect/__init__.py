# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""MAPLE Connect. Install trusted operations behind an actor-scoped gateway."""

from .contract import ConnectError, Operation
from .gateway import Gateway
from .host import EnvironmentSecrets, SQLiteAudit
from .local import local_operations
from .mcp import LoopbackClient, discover

__all__ = [
    "ConnectError",
    "Operation",
    "Gateway",
    "EnvironmentSecrets",
    "SQLiteAudit",
    "local_operations",
    "LoopbackClient",
    "discover",
]
