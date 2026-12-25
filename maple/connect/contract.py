# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Host-facing contract for trusted MAPLE Connect plugins."""

from dataclasses import dataclass, field
from typing import Any, Callable, Dict, Optional, Tuple


class ConnectError(Exception):
    """Public failure with a content-free code."""

    def __init__(self, code: str):
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Operation:
    """An operation with required string arguments and a JSON result."""

    name: str
    description: str
    fields: Tuple[str, ...]
    handler: Callable[[Dict[str, str], Optional[str]], Any] = field(repr=False)
    approval: bool = True
    credential: Optional[str] = None
