# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Request lifecycle and safe error classification for trusted hosts."""

from __future__ import annotations

import hashlib
import re
import threading
import time
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any, Callable, Iterator, TypeVar

from .health import Health
from .quota import Budget, QuotaError, _positive
from .telemetry import _COMPONENTS, Recorder

_T = TypeVar("_T")
_trace: ContextVar[tuple[object, str] | None] = ContextVar(
    "maple_operations_trace", default=None
)
_LABEL = re.compile(r"[A-Za-z0-9_.:-]{1,128}")
_ERRORS = {
    400: ("INVALID_REQUEST", "Request rejected."),
    401: ("UNAUTHENTICATED", "Authentication required."),
    403: ("FORBIDDEN", "Operation denied."),
    404: ("NOT_FOUND", "Resource unavailable."),
    409: ("CONFLICT", "Check current state before proceeding."),
    429: ("RATE_LIMIT_EXCEEDED", "Admission budget exhausted."),
    500: ("INTERNAL_ERROR", "Operation failed. Verify outcome before retry."),
    503: ("UNAVAILABLE", "Service unavailable."),
    504: ("TIMEOUT", "Deadline exceeded. Verify outcome before retry."),
}


class Failure(Exception):
    """Content-free failure. Retry hints apply only to pre-dispatch rejection."""

    def __init__(self, request: Request, status: int, *, rejected: bool = False):
        self.status = status
        code, message = _ERRORS[status]
        self.error = dict(
            code="MAPLE_" + code,
            message=message,
            component=request.component,
            request_id=request.request_id,
            trace_id=request.trace_id,
            retryable=rejected and status in (429, 503),
            retry_after_seconds=request.delay or None,
        )
        super().__init__(self.error["code"])


class TenantCapacity:
    """Thread-safe concurrent cost ceiling per host-selected tenant.

    Share one instance across process-local boundaries. The limit must be a
    positive integer below 2**31. Only tenants with active work occupy space.
    """

    def __init__(self, limit: int) -> None:
        if not _positive(limit):
            raise ValueError("invalid tenant capacity")
        self._limit = limit
        self._active: dict[str, int] = {}
        self._lock = threading.Lock()

    @property
    def limit(self) -> int:
        """Maximum concurrent cost for each independent tenant."""
        return self._limit

    def _enter(self, tenant: str, cost: int) -> bool:
        with self._lock:
            total = self._active.get(tenant, 0) + cost
            if total > self.limit:
                return False
            self._active[tenant] = total
            return True

    def _leave(self, tenant: str, cost: int) -> None:
        with self._lock:
            self._active[tenant] -= cost
            if not self._active[tenant]:
                del self._active[tenant]


class Request:
    def __init__(self, owner: Boundary, component: str):
        if type(component) is not str or component not in _COMPONENTS:
            raise ValueError("unknown operations component")
        self.owner = owner
        self.component = component
        self.request_id = uuid.uuid4().hex
        parent = _trace.get()
        self.trace_id = (
            parent[1]
            if parent is not None and parent[0] is owner._domain
            else uuid.uuid4().hex
        )
        self.status = 500
        self.delay = 0
        self._active = False
        self._checked = False
        self._reserved = 0

    def admit(self, actor: str, cost: int = 1) -> bool:
        if self._checked:
            raise RuntimeError("admission already checked")
        self._checked = True
        if type(actor) is not str or not _LABEL.fullmatch(actor):
            raise ValueError("invalid opaque actor")
        if not _positive(cost):
            raise ValueError("invalid cost")
        self.status = 503
        self._active = self.owner.health.enter()
        if not self._active:
            return False
        # A busy tenant must not spend its fixed-window budget.
        capacity = self.owner._capacity
        if capacity is not None:
            if cost > capacity.limit:
                self.status = 400
                return False
            if not capacity._enter(self.owner.tenant, cost):
                self.status = 429
                return False
            self._reserved = cost
        quota = self.owner.quota
        if quota is not None:
            labels = {
                "service": self.component,
                "tenant": self.owner.tenant,
                "actor": hashlib.sha256(
                    (self.owner.tenant + "\0" + actor).encode()
                ).hexdigest(),
            }
            limits = quota.limits
            if cost > min(limits.values()):
                self.status = 400
                return False
            try:
                self.delay = quota.consume({k: labels[k] for k in limits}, cost)
            except QuotaError:
                return False
            if self.delay:
                self.status = 429
                return False
        self.status = 500
        return True

    def headers(self, status: int) -> dict[str, str]:
        self.status = int(status)
        result = {"X-Request-ID": self.request_id, "X-Trace-ID": self.trace_id}
        if self.delay:
            result["Retry-After"] = str(self.delay)
        if status in _ERRORS:
            result["X-MAPLE-Error"] = "MAPLE_" + _ERRORS[status][0]
        return result


class Boundary:
    """One tenant. Attach before serving, or wrap a synchronous callable."""

    def __init__(
        self,
        tenant: str,
        *,
        quota: Budget | None = None,
        recorder: Recorder | None = None,
        max_active: int = 32,
        tenant_capacity: TenantCapacity | None = None,
    ):
        if type(tenant) is not str or not _LABEL.fullmatch(tenant):
            raise ValueError("invalid tenant")
        if quota is not None and (
            not isinstance(quota, Budget)
            or not quota.limits.keys() <= {"service", "tenant", "actor"}
        ):
            raise ValueError("unsupported quota")
        if recorder is not None and not isinstance(recorder, Recorder):
            raise ValueError("invalid recorder")
        self._tenant = tenant
        if tenant_capacity is not None and not isinstance(
            tenant_capacity, TenantCapacity
        ):
            raise ValueError("invalid tenant capacity")
        self._capacity = tenant_capacity
        self._domain = object()
        self.quota = quota
        self.health = Health(max_active)
        self._recorder = recorder if recorder is not None else Recorder()
        self._recorder._bind(tenant)

    @property
    def tenant(self) -> str:
        return self._tenant

    @property
    def recorder(self) -> Recorder:
        return self._recorder

    def attach(self, server: Any) -> None:
        if (
            not hasattr(server, "_maple_operations")
            or server._maple_operations is not None
            or getattr(server, "_server", None) is not None
        ):
            raise ValueError("expected an unconfigured MAPLE host")
        server._maple_operations = self

    @contextmanager
    def request(self, component: str) -> Iterator[Request]:
        request = Request(self, component)
        token = _trace.set((self._domain, request.trace_id))
        timestamp = time.time_ns() // 1_000_000
        start = time.monotonic_ns()
        try:
            yield request
        finally:
            # Unused admissions expire with their cleanup scope.
            if self._capacity is not None:
                request._checked = True
            try:
                _trace.reset(token)
                self.recorder.record(
                    dict(
                        component=component,
                        request_id=request.request_id,
                        trace_id=request.trace_id,
                        status=request.status,
                        timestamp_ms=timestamp,
                        duration_ms=(time.monotonic_ns() - start) // 1_000_000,
                    )
                )
            finally:
                if self._capacity is not None and request._reserved:
                    self._capacity._leave(self.tenant, request._reserved)
                if request._active:
                    self.health.leave()

    def call(
        self, component: str, actor: str, work: Callable[[], _T], *, cost: int = 1
    ) -> _T:
        """Invoke once. The host must unwrap Result failures inside work."""
        from ..connect.contract import ConnectError

        with self.request(component) as request:
            if not request.admit(actor, cost):
                raise Failure(request, request.status, rejected=True)
            try:
                result = work()
            except Failure as exc:
                request.status = exc.status
            except ConnectError as exc:
                request.status = {
                    "busy": 503,
                    "rate_limited": 429,
                    "circuit_open": 503,
                    "invalid": 400,
                    "denied": 403,
                    "forbidden": 403,
                }.get(exc.code, 500)
            except TimeoutError:
                request.status = 504
            except PermissionError:
                request.status = 403
            except Exception:
                request.status = 500
            else:
                request.status = 200
                return result
            # Raise outside the except block to avoid retaining sensitive causes.
            raise Failure(request, request.status)


def _limited_boundary(
    tenant: str, capacity: TenantCapacity, **options: Any
) -> Boundary:
    if not isinstance(capacity, TenantCapacity):
        raise ValueError("invalid tenant capacity")
    return Boundary(tenant, tenant_capacity=capacity, **options)
