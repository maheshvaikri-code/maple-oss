# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Host-owned, writer-backed registry. Only trusted local code can execute."""

import json
import re
from dataclasses import asdict
from typing import Any, Callable, Dict, List, Optional, Tuple
from uuid import uuid4

from ..autonomy.tools import ToolRegistry
from . import shared_guard as guard
from .contract import ConnectError, Operation
from .control_store import _Doc, _Store
from .gateway import _ID, _NAME, _matches, _metadata_only, _principal
from .manager import _SHED, ConnectorManager, _Access, _Binding, _policy, _View
from .reporting import compatibility
from .resilience import Limits

_VERSION = re.compile("[a-f0-9]{32}")
_KEYS = set(
    "schema tenant operation deployment fields approval credential "
    "installation version revision policy enabled limits lease state".split()
)


def _rules(tenant: str, op: Operation, access: _Access) -> _Doc:
    policy = _policy(tenant, op, access)
    result: _Doc = {}
    for actor, rules in policy.items():
        result[actor] = {}
        for key, values in rules.items():
            if key not in ("resource", "id", "recipient") or any(
                not _matches(_ID, v) for v in values
            ):
                raise ConnectError("invalid")
            result[actor][key] = sorted(values)
    return result


def _spec(op: Operation, deployment: str, allow_custom: bool) -> _Doc:
    kind = compatibility(op)
    if (
        not _matches(_ID, deployment)
        or type(allow_custom) is not bool
        or kind == "incompatible"
        or (kind == "custom" and not allow_custom)
    ):
        raise ConnectError("invalid")
    return dict(
        operation=op.name,
        deployment=deployment,
        fields=list(op.fields),
        approval=op.approval,
        credential=op.credential,
    )


def _bounds(doc: _Doc) -> None:
    lease = doc["lease"]
    if type(lease) not in (int, float) or not 0.001 <= lease <= 86400:
        raise ConnectError("invalid")
    # Reserve room for a full window and all live leases.
    if len(json.dumps(dict(doc, state=None))) > 512 * 1024:
        raise ConnectError("invalid")


def _check(doc: _Doc, tenant: str) -> Operation:
    """Decode only a metadata contract. Never load a handler from storage."""
    try:
        op = Operation(
            doc["operation"],
            "metadata",
            tuple(doc["fields"]),
            _metadata_only,
            doc["approval"],
            doc["credential"],
        )
        if (
            doc.keys() == _KEYS
            and doc["tenant"] == tenant
            and type(doc["schema"]) is int
            and doc["schema"] == 1
            and type(doc["revision"]) is int
            and doc["revision"] > 0
            and type(doc["enabled"]) is bool
            and _matches(_VERSION, doc["installation"])
            and _matches(_VERSION, doc["version"])
            and _spec(op, doc["deployment"], True).items() <= doc.items()
            and _rules(tenant, op, doc["policy"]) == doc["policy"]
        ):
            _bounds(doc)
            limits = Limits(**doc["limits"])
            if asdict(limits) == doc["limits"]:
                guard.validate(doc["state"], limits)
                return op
    except (KeyError, TypeError, ValueError, ConnectError):
        pass
    raise ConnectError("control_unavailable")


class _RemoteGuard:
    def __init__(self, store: _Store, doc: _Doc):
        self.store = store
        self.tenant = doc["tenant"]
        self.name = doc["operation"]
        self.installation = doc["installation"]
        self.version = doc["version"]

    def _matches(self, row: Optional[_Doc]) -> bool:
        if row is None:
            return False
        _check(row, self.tenant)
        return bool(
            row["enabled"]
            and row["installation"] == self.installation
            and row["version"] == self.version
        )

    def current(self, ticket: object) -> bool:
        if ticket is None:
            return self._matches(self.store.read(self.tenant, self.name))

        def ready(row: Optional[_Doc], now: float) -> Tuple[Optional[_Doc], bool]:
            return row, bool(
                row
                and self._matches(row)
                and isinstance(ticket, str)
                and guard.valid(row["state"], ticket, now)
            )

        return self.store.transact(self.tenant, self.name, ready)

    def acquire(self) -> str:
        def reserve(row: Optional[_Doc], now: float) -> Tuple[_Doc, str]:
            if row is None or not self._matches(row):
                raise ConnectError("denied")
            return row, guard.acquire(
                row["state"], Limits(**row["limits"]), now, row["lease"]
            )

        ticket = self.store.transact(self.tenant, self.name, reserve)
        if ticket in _SHED:
            raise ConnectError(ticket)
        return ticket

    def finish(self, ticket: object, outcome: str) -> None:
        def settle(row: Optional[_Doc], now: float) -> Tuple[_Doc, bool]:
            if row is None or not isinstance(ticket, str):
                raise ConnectError("failed")
            _check(row, self.tenant)
            if row["installation"] != self.installation:
                raise ConnectError("failed")
            return row, guard.finish(row["state"], ticket, outcome, now)

        if not self.store.transact(self.tenant, self.name, settle):
            raise ConnectError("failed")

    def snapshot(self) -> Dict[str, object]:
        def inspect(row: Optional[_Doc], now: float) -> Tuple[_Doc, Dict[str, object]]:
            if row is None or not self._matches(row):
                raise ConnectError("conflict")
            return row, guard.snapshot(row["state"], Limits(**row["limits"]), now)

        return self.store.transact(self.tenant, self.name, inspect)


class _Runtime(ConnectorManager):
    def _current(self, binding: _Binding, ticket: object = None) -> bool:
        return isinstance(binding.guard, _RemoteGuard) and binding.guard.current(ticket)


class DistributedConnectorManager:
    """Trusted admin SDK and worker. Only expose actor registries to agents."""

    def __init__(
        self,
        tenant: str,
        store: _Store,
        *,
        audit: Callable[[str, str, str, str, str], object],
        approve: Optional[Callable[[str, str, str, Dict[str, str]], bool]] = None,
        resolve: Optional[Callable[[str, str], str]] = None,
        observe: Optional[Callable[[str, str, str, str, str, int], None]] = None,
    ):
        self._runtime = _Runtime(
            tenant, audit=audit, approve=approve, resolve=resolve, observe=observe
        )
        self._tenant = tenant
        self._store = store
        self._local: Dict[str, Tuple[str, Operation, str]] = {}

    def install(
        self,
        operation: Operation,
        access: _Access,
        *,
        deployment: str,
        enabled: bool = True,
        limits: Limits = Limits(),
        lease: float = 60,
        allow_custom: bool = False,
    ) -> str:
        """Create once and attach locally. Return the opaque edit token."""
        spec = _spec(operation, deployment, allow_custom)
        if type(enabled) is not bool:
            raise ConnectError("invalid")
        state = guard.new_state()
        guard.validate(state, limits)
        doc: _Doc = dict(
            spec,
            tenant=self._tenant,
            schema=1,
            revision=1,
            installation=uuid4().hex,
            version=uuid4().hex,
            enabled=enabled,
            limits=asdict(limits),
            lease=lease,
            policy=_rules(self._tenant, operation, access),
            state=state,
        )
        _bounds(doc)

        def create(row: Optional[_Doc], now: float) -> Tuple[_Doc, str]:
            if row is not None:
                raise ConnectError("conflict")
            return doc, doc["version"]

        with self._runtime._lock:
            version = self._store.transact(self._tenant, operation.name, create)
            self._local[operation.name] = (doc["installation"], operation, deployment)
            return version

    def attach(
        self, operation: Operation, *, deployment: str, allow_custom: bool = False
    ) -> str:
        """Explicitly trust this node's implementation of the installed deployment."""
        spec = _spec(operation, deployment, allow_custom)
        with self._runtime._lock:
            row = self._store.read(self._tenant, operation.name)
            if row is None:
                raise ConnectError("invalid")
            _check(row, self._tenant)
            if not spec.items() <= row.items():
                raise ConnectError("conflict")
            self._local[operation.name] = (row["installation"], operation, deployment)
            return str(row["version"])

    def _edit(
        self, name: str, expected: str, change: Callable[[_Doc, Operation, float], bool]
    ) -> str:
        if not _matches(_NAME, name) or not _matches(_VERSION, expected):
            raise ConnectError("invalid")

        def apply(row: Optional[_Doc], now: float) -> Tuple[Optional[_Doc], str]:
            if row is None:
                raise ConnectError("conflict")
            op = _check(row, self._tenant)
            if row["version"] != expected:
                raise ConnectError("conflict")
            if not change(row, op, now):
                return None, ""
            row.update(revision=row["revision"] + 1, version=uuid4().hex)
            _bounds(row)
            return row, row["version"]

        return self._store.transact(self._tenant, name, apply)

    def set_enabled(self, name: str, enabled: bool, *, expected: str) -> str:
        """Pause or resume, preserving shared capacity and breaker state."""
        if type(enabled) is not bool:
            raise ConnectError("invalid")

        def toggle(row: _Doc, op: Operation, now: float) -> bool:
            row["enabled"] = enabled
            return True

        return self._edit(name, expected, toggle)

    def set_access(self, name: str, access: _Access, *, expected: str) -> str:
        """Replace all grants. An empty mapping revokes every actor."""

        def replace(row: _Doc, op: Operation, now: float) -> bool:
            row["policy"] = _rules(self._tenant, op, access)
            return True

        return self._edit(name, expected, replace)

    def remove(self, name: str, *, expected: str) -> None:
        """Retire an idle installation. Reinstallation requires fresh attachments."""

        def retire(row: _Doc, op: Operation, now: float) -> bool:
            if guard.snapshot(row["state"], Limits(**row["limits"]), now)["in_flight"]:
                raise ConnectError("busy")
            return False

        with self._runtime._lock:
            self._edit(name, expected, retire)
            self._local.pop(name, None)

    def _attached(self, row: _Doc) -> Optional[Operation]:
        with self._runtime._lock:
            local = self._local.get(row["operation"])
        if local:
            installation, op, deployment = local
            if (
                installation == row["installation"]
                and _spec(op, deployment, True).items() <= row.items()
            ):
                return op
        return None

    def _view(self, actor: str, name: Optional[str] = None) -> _View:
        _principal(self._tenant, actor)
        if name is None:
            rows = self._store.rows(self._tenant)
        else:
            if not _matches(_NAME, name):
                raise ConnectError("invalid")
            row = self._store.read(self._tenant, name)
            rows = [] if row is None else [row]
        selected = {}
        for doc in rows:
            _check(doc, self._tenant)
            op = self._attached(doc)
            if op and doc["enabled"] and actor in doc["policy"]:
                selected[op.name] = _Binding(
                    op,
                    _policy(self._tenant, op, {actor: doc["policy"][actor]}),
                    True,
                    doc["revision"],
                    Limits(**doc["limits"]),
                    _RemoteGuard(self._store, doc),
                    compatibility(op),
                )
        return _View(self._runtime, actor, selected)

    def call(self, actor: str, name: str, arguments: Dict[str, str]) -> Any:
        """Attempt once with the current policy."""
        return self._view(actor, name).call(self._tenant, actor, name, arguments)

    def registry(self, actor: str) -> ToolRegistry:
        """Build a registry pinned to the current policy versions."""
        return self._view(actor).registry(self._tenant, actor)

    def search(self, actor: str, query: str = "") -> List[Operation]:
        """Return only authorized local metadata."""
        return self._view(actor).search(self._tenant, actor, query)

    def report(self) -> _Doc:
        """Shared health and policy counts, plus this worker's sink failures."""
        rows, now = self._store.snapshot(self._tenant)
        operations = []
        for row in rows:
            op = _check(row, self._tenant)
            health = guard.snapshot(row["state"], Limits(**row["limits"]), now)
            operations.append(
                dict(
                    operation=op.name,
                    revision=row["revision"],
                    version=row["version"],
                    enabled=row["enabled"],
                    attached=self._attached(row) is not None,
                    actors=len(row["policy"]),
                    compatibility=compatibility(op),
                    limits=row["limits"],
                    health=health,
                )
            )
        with self._runtime._lock:
            return dict(
                revision=sum(r["revision"] for r in operations),
                operations=operations,
                observe_failures=self._runtime._observe_failures,
                audit_failures=self._runtime._audit_failures,
            )
