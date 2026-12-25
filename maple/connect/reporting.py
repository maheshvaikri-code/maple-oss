# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Offline connector contracts and opt-in local telemetry."""

import hashlib
import time
from typing import Iterator, List, NamedTuple, Tuple, TypedDict
from uuid import uuid4

from ..observe import Event, Ledger
from . import chat, email, messaging, notify
from .business import business_inventory
from .contract import ConnectError, Operation
from .data import data_inventory
from .devops import developer_inventory
from .gateway import _ID, _matches, _validate
from .local import local_operations
from .workplace import workplace_inventory

__all__ = ["connector_inventory", "compatibility", "ObserveSink"]


class _Contract(NamedTuple):
    name: str
    family: str
    category: str
    fields: Tuple[str, ...]
    approval: bool
    credential: bool
    title: str


def _contracts() -> Iterator[_Contract]:
    # Binding a local operation does no I/O. Discard the handler immediately.
    for op in local_operations("/"):
        yield _Contract(
            op.name,
            "local",
            "local",
            op.fields,
            op.approval,
            op.credential is not None,
            op.description,
        )
    for category, module in (
        ("email", email),
        ("chat", chat),
        ("notifications", notify),
        ("mobile", messaging),
    ):
        for provider in module.__all__:
            yield _Contract(
                provider + ".send",
                "messaging",
                category,
                messaging._FIELDS,
                True,
                True,
                provider,
            )
    for family, inventory in (
        ("devops", developer_inventory),
        ("data", data_inventory),
        ("business", business_inventory),
        ("workplace", workplace_inventory),
    ):
        for row in inventory():
            # Provider parameters are bound by the host behind a resource alias.
            yield _Contract(
                row["operation"],
                family,
                row["category"],
                ("resource",),
                row["approval"],
                row["auth"] != "none",
                row["title"],
            )


_CATALOG = {contract.name: contract for contract in _contracts()}


class _InventoryRow(TypedDict):
    operation: str
    category: str
    family: str
    fields: List[str]
    approval: bool
    qualification: str


def connector_inventory(query: str = "") -> List[_InventoryRow]:
    """Search packaged contracts by name, title, family or category (128 chars max)."""
    if type(query) is not str or len(query) > 128:
        raise ConnectError("invalid")
    needle = query.casefold()
    return [
        _InventoryRow(
            operation=name,
            category=c.category,
            family=c.family,
            fields=list(c.fields),
            approval=c.approval,
            qualification="synthetic",
        )
        for name, c in sorted(_CATALOG.items())
        if needle in f"{name} {c.title} {c.family} {c.category}".casefold()
    ]


def compatibility(operation: Operation) -> str:
    """Compare a valid binding's declared contract without invoking its handler."""
    _validate(operation)
    contract = _CATALOG.get(operation.name)
    if contract is None:
        return "custom"
    if (
        operation.fields == contract.fields
        and operation.approval == contract.approval
        and (operation.credential is not None) == contract.credential
    ):
        return "compatible"
    return "incompatible"


_STATUS = {
    "success": "ok",
    "failed": "error",
    "invalid": "error",
    "denied": "denied",
    "audit_unavailable": "error",
    "rate_limited": "denied",
    "busy": "denied",
    "circuit_open": "denied",
}
_PREFIX = "connect.sha256."


class ObserveSink:
    """Thread-safe terminal event writer for a single tenant's local Ledger.

    Use Ledger(path, ObserveSink.identifier(tenant)). Supply only host-issued
    pseudonyms. Each call creates a distinct event with the outcome in its ID.
    Invalid metadata raises ConnectError("invalid"). Storage failures raise
    ConnectError("observe_unavailable"). Never retry a connector on this basis.
    """

    def __init__(self, ledger: Ledger, producer: str = "connect") -> None:
        if not isinstance(ledger, Ledger):
            raise ConnectError("invalid")
        self._ledger = ledger
        self._producer = self.identifier(producer)

    @staticmethod
    def identifier(value: str) -> str:
        """Map Connect pseudonyms to Observe's 96-character namespace."""
        if not _matches(_ID, value):
            raise ConnectError("invalid")
        # Reserve the entire digest namespace, including for short input IDs.
        if len(value) > 96 or value.startswith(_PREFIX):
            return _PREFIX + hashlib.sha256(value.encode("ascii")).hexdigest()
        return value

    def __call__(
        self,
        tenant: str,
        actor: str,
        name: str,
        event: str,
        request_id: str,
        duration_ms: int,
    ) -> None:
        """Record one terminal outcome, hiding names outside the packaged catalog."""
        if (
            self.identifier(tenant) != self._ledger.tenant
            or type(name) is not str
            or type(event) is not str
            or event not in _STATUS
            or type(duration_ms) is not int
            or not 0 <= duration_ms < 2**63
        ):
            raise ConnectError("invalid")
        observation = Event(
            tenant=self._ledger.tenant,
            producer=self._producer,
            event_id=f"{event}:{uuid4().hex}",
            trace_id=self.identifier(request_id),
            timestamp_ms=time.time_ns() // 1_000_000,
            kind="tool",
            status=_STATUS[event],
            agent=self.identifier(actor),
            duration_ms=duration_ms,
            tool=name if name in _CATALOG else "custom",
        )
        try:
            self._ledger.append([observation])
        except ValueError:
            raise ConnectError("observe_unavailable") from None
