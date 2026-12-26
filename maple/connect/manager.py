# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Tenant-scoped host controls. Never give the manager to an untrusted actor."""

import inspect
import time
from collections import deque
from dataclasses import asdict, dataclass, replace
from threading import RLock
from typing import (
    Any,
    Callable,
    Collection,
    Deque,
    Dict,
    FrozenSet,
    List,
    Mapping,
    Optional,
    Protocol,
    Tuple,
)

from ..autonomy.tools import ToolRegistry
from .contract import ConnectError, Operation
from .gateway import _MAX_VALUE, _NAME, Gateway, _Grant, _matches, _principal, _snapshot
from .reporting import compatibility
from .resilience import Guard, Limits

_Access = Mapping[str, Mapping[str, Collection[str]]]
_Policy = Dict[str, Dict[str, FrozenSet[str]]]
_SHED = ("busy", "rate_limited", "circuit_open")


def _policy(tenant: str, op: Operation, access: _Access) -> _Policy:
    if not isinstance(access, Mapping) or len(access) > 1024:
        raise ConnectError("invalid")
    required = {"resource", "recipient", "id"}.intersection(op.fields)
    result: _Policy = {}
    for actor, rules in access.items():
        _principal(tenant, actor)
        if not isinstance(rules, Mapping) or not required.issubset(rules):
            raise ConnectError("invalid")
        result[actor] = {}
        for key, values in rules.items():
            if (
                type(key) is not str
                or key not in op.fields
                or type(values) not in (list, tuple, set, frozenset)
                or not 1 <= len(values) <= 256
                or any(
                    type(v) is not str
                    or not 1 <= len(v) <= _MAX_VALUE
                    or not v.isprintable()
                    for v in values
                )
            ):
                raise ConnectError("invalid")
            result[actor][key] = frozenset(values)
    return result


class _Admission(Protocol):
    def acquire(self) -> object: ...
    def finish(self, ticket: object, outcome: str) -> None: ...
    def snapshot(self) -> Dict[str, object]: ...


@dataclass(frozen=True, repr=False)
class _Binding:
    op: Operation
    policy: _Policy
    enabled: bool
    revision: int
    limits: Limits
    guard: _Admission
    contract: str


class ConnectorManager:
    """Host-only, thread-safe control of one tenant's connectors in one process."""

    def __init__(
        self,
        tenant: str,
        *,
        audit: Callable[[str, str, str, str, str], object],
        approve: Optional[Callable[[str, str, str, Dict[str, str]], bool]] = None,
        resolve: Optional[Callable[[str, str], str]] = None,
        observe: Optional[Callable[[str, str, str, str, str, int], None]] = None,
        clock: Callable[[], float] = time.monotonic,
    ):
        _principal(tenant, "host")
        for callback in (audit, approve, resolve, observe, clock):
            if callback is not None and (
                not callable(callback) or inspect.iscoroutinefunction(callback)
            ):
                raise ConnectError("invalid")
        if audit is None or clock is None:
            raise ConnectError("invalid")
        self._tenant = tenant
        self._audit = audit
        self._approve = approve
        self._resolve = resolve
        self._observe = observe
        self._clock = clock
        self._lock = RLock()
        self._installed: Dict[str, _Binding] = {}
        self._revision = 0
        self._history: Deque[Dict[str, Any]] = deque(maxlen=256)
        self._observe_failures = 0
        self._audit_failures = 0

    def _change(self, name: str, action: str) -> int:
        self._revision += 1
        self._history.append(
            dict(operation=name, action=action, revision=self._revision)
        )
        return self._revision

    def install(
        self,
        operation: Operation,
        access: _Access,
        *,
        enabled: bool = True,
        limits: Limits = Limits(),
        allow_custom: bool = False,
    ) -> None:
        """Install with exact resource, recipient or ID selectors for each actor."""
        contract = compatibility(operation)
        if (
            type(enabled) is not bool
            or type(allow_custom) is not bool
            or contract == "incompatible"
            or (contract == "custom" and not allow_custom)
        ):
            raise ConnectError("invalid")
        policy = _policy(self._tenant, operation, access)
        guard = Guard(limits, self._clock)
        name = operation.name
        with self._lock:
            if name in self._installed or len(self._installed) >= 1024:
                raise ConnectError("invalid")
            revision = self._change(name, "install")
            self._installed[name] = _Binding(
                operation, policy, enabled, revision, limits, guard, contract
            )

    def _get(self, name: str) -> _Binding:
        if not _matches(_NAME, name) or name not in self._installed:
            raise ConnectError("invalid")
        return self._installed[name]

    def set_enabled(self, name: str, enabled: bool) -> None:
        """Pause or resume without clearing capacity and breaker state."""
        if type(enabled) is not bool:
            raise ConnectError("invalid")
        with self._lock:
            binding = self._get(name)
            if binding.enabled != enabled:
                revision = self._change(name, "enable" if enabled else "disable")
                self._installed[name] = replace(
                    binding, enabled=enabled, revision=revision
                )

    def set_access(self, name: str, access: _Access) -> None:
        """Replace all grants for an operation. An empty mapping revokes everyone."""
        with self._lock:
            binding = self._get(name)
        policy = _policy(self._tenant, binding.op, access)
        with self._lock:
            if self._get(name) is not binding:
                raise ConnectError("conflict")
            self._installed[name] = replace(
                binding, policy=policy, revision=self._change(name, "access")
            )

    def remove(self, name: str) -> None:
        """Retire a binding. In-progress actions may still complete."""
        with self._lock:
            self._get(name)
            del self._installed[name]
            self._change(name, "remove")

    def _current(self, binding: _Binding, ticket: object = None) -> bool:
        with self._lock:
            return self._installed.get(binding.op.name) is binding

    def _view(self, actor: str, name: Optional[str] = None) -> "_View":
        _principal(self._tenant, actor)
        if name is not None and not _matches(_NAME, name):
            raise ConnectError("invalid")
        with self._lock:
            selected = {
                key: b
                for key, b in self._installed.items()
                if (name is None or key == name) and b.enabled and actor in b.policy
            }
        return _View(self, actor, selected)

    def registry(self, actor: str) -> ToolRegistry:
        """Build a Core registry pinned to the current binding revisions."""
        return self._view(actor).registry(self._tenant, actor)

    def search(self, actor: str, query: str = "") -> List[Operation]:
        """Return approved metadata without handlers or credential aliases."""
        return self._view(actor).search(self._tenant, actor, query)

    def call(self, actor: str, name: str, arguments: Dict[str, str]) -> Any:
        """Dispatch at most once with the actor's current policy."""
        return self._view(actor, name).call(self._tenant, actor, name, arguments)

    def report(self) -> Dict[str, Any]:
        """Detached policy and health report without credentials or selectors."""
        with self._lock:
            rows = [
                dict(
                    operation=name,
                    revision=b.revision,
                    enabled=b.enabled,
                    actors=len(b.policy),
                    compatibility=b.contract,
                    contract_qualification=(
                        "synthetic" if b.contract == "compatible" else "unqualified"
                    ),
                    limits=asdict(b.limits),
                    health=b.guard.snapshot(),
                )
                for name, b in sorted(self._installed.items())
            ]
            return dict(
                revision=self._revision,
                operations=rows,
                changes=[row.copy() for row in self._history],
                observe_failures=self._observe_failures,
                audit_failures=self._audit_failures,
            )


class _View(Gateway):
    """Immutable grant snapshot with live revocation checks on the original manager."""

    def __init__(
        self, owner: ConnectorManager, actor: str, bindings: Dict[str, _Binding]
    ):
        self._owner = owner
        self._bindings = bindings
        super().__init__(
            (b.op for b in bindings.values()),
            ((owner._tenant, actor, name) for name in bindings),
            audit=owner._audit,
            approve=owner._approve,
            resolve=owner._resolve,
        )

    def _execute(
        self, grant: _Grant, op: Operation, args: Dict[str, str]
    ) -> Tuple[str, Any]:
        tenant, actor, name = grant
        binding = self._bindings[name]
        rules = binding.policy[actor]
        if not self._owner._current(binding) or any(
            args[k] not in allowed for k, allowed in rules.items()
        ):
            return "denied", None
        if op.approval and (
            self._approve is None or self._approve(*grant, args.copy()) is not True
        ):
            return "denied", None
        if not self._owner._current(binding):
            return "denied", None
        try:
            ticket = binding.guard.acquire()
        except ConnectError as exc:
            if exc.code in _SHED:
                return exc.code, None
            raise
        outcome = "failed"
        try:
            secret = None
            if op.credential is not None:
                if self._resolve is None:
                    return "failed", None
                secret = self._resolve(tenant, op.credential)
                if type(secret) is not str or not secret:
                    return "failed", None
            if not self._owner._current(binding, ticket):
                outcome = "cancelled"
                return "denied", None
            result = _snapshot(op.handler(args, secret), secret)
            outcome = "success"
            return outcome, result
        finally:
            binding.guard.finish(ticket, outcome)

    def _record(self, grant: _Grant, event: str, request_id: str) -> None:
        # Preserve ADR 202's existing event vocabulary.
        super()._record(grant, "denied" if event in _SHED else event, request_id)

    def _run(self, grant: _Grant, arguments: Dict[str, str], request_id: str) -> Any:
        start = time.monotonic_ns()
        event = "failed"
        try:
            output = super()._run(grant, arguments, request_id)
            event = "success"
            return output
        except ConnectError as exc:
            event = exc.code
            if event == "audit_unavailable":
                with self._owner._lock:
                    self._owner._audit_failures += 1
            raise
        finally:
            sink = self._owner._observe
            if sink is not None:
                elapsed = (time.monotonic_ns() - start) // 1_000_000
                try:
                    sink(*grant, event, request_id, elapsed)
                except Exception:
                    with self._owner._lock:
                        self._owner._observe_failures += 1
