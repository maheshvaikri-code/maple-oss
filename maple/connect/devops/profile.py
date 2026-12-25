# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Private, operator-installed contracts for narrow metadata reads."""

from dataclasses import dataclass
from typing import Any, Callable, Dict, Tuple, Type, TypeVar

from ..contract import ConnectError

Parts = Tuple[str, ...]
Data = Dict[str, Any]
_T = TypeVar("_T")


def require(condition: bool) -> None:
    if not condition:
        raise ConnectError("failed")


def field(data: Data, path: str, kind: Type[_T]) -> _T:
    """Read an exact type, rejecting booleans in integer fields."""
    value: Any = data
    for key in path.split("."):
        if type(value) is not dict or key not in value:
            raise ConnectError("failed")
        value = value[key]
    if type(value) is not kind:
        raise ConnectError("failed")
    if isinstance(value, str):
        require(0 < len(value) <= 512 and value.isprintable())
    return value


@dataclass(frozen=True)
class Profile:
    title: str
    host: str
    params: Parts
    path: str
    auth: str
    project: Callable[[Data, Parts], Data]
    headers: Tuple[Tuple[str, str], ...] = ()
