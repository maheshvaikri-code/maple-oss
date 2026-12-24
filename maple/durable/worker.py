# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Synchronous, single-flight execution of local durable workflow handlers."""

from __future__ import annotations

import json
import re
from datetime import timedelta
from threading import Event, Lock, Thread
from time import monotonic
from types import TracebackType
from typing import Any, Callable, Dict, Mapping

from .db import Database, DurableError
from .registry import Registry

__all__ = ["DurableWorker"]

_Handler = Callable[[Any, Dict[str, Any], str], object]
_MAX_OUTPUT_BYTES = 65536
_JOIN_SECONDS = 12  # Allow the database socket timeout to elapse.


class _Heartbeat:
    """One renewal stream. The owner checks for failure before proceeding."""

    def __init__(self, ttl: int, renew: Callable[[], object]) -> None:
        self._stop = Event()
        self._failure: Exception | None = None

        def beat() -> None:
            try:
                while not self._stop.wait(ttl / 3):
                    renew()
            except Exception as exc:
                self._failure = exc
                self._stop.set()

        self._thread = Thread(target=beat, name="maple-renew", daemon=True)
        self._thread.start()

    def check(self) -> None:
        if self._stop.is_set() and self._failure is not None:
            raise self._failure

    def close(self) -> None:
        self._stop.set()
        self._thread.join(_JOIN_SECONDS)
        if self._thread.is_alive():
            raise DurableError("RENEWAL_TIMEOUT")
        self.check()


def _validate(value: object) -> None:
    # json.dumps silently converts non-string keys and tuples. PostgreSQL
    # jsonb also rejects U+0000 even when correctly escaped.
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str) or "\0" in key:
                raise ValueError
            _validate(item)
    elif isinstance(value, list):
        for item in value:
            _validate(item)
    elif isinstance(value, str):
        if "\0" in value:
            raise ValueError
    elif value is not None and not isinstance(value, (int, float)):
        raise ValueError


def _invoke(handler: _Handler, claim: dict[str, Any]) -> tuple[str, str]:
    try:
        result = handler(claim["payload"], claim["prior"], claim["effect_key"])
        _validate(result)
        output = json.dumps(
            result, allow_nan=False, ensure_ascii=False, separators=(",", ":")
        )
        if len(output.encode("utf-8")) > _MAX_OUTPUT_BYTES:
            raise ValueError
        return "success", output
    except Exception:
        # User exceptions can carry secrets. The authority decides retry
        # versus reconciliation based on the immutable action policy.
        return "error", "null"


class DurableWorker:
    """Run one local handler per claim, renewing registration even when idle.

    Use a single owner for context entry and exit. Concurrent run_once calls
    raise WORKER_BUSY. Handlers receive (payload, prior, effect_key) and must
    enforce their own timeouts and provider idempotency. Results are limited
    to 65536 bytes of UTF-8 JSON. Lease length is 1–300 whole seconds.

    With a worker grant for echo@1::

        with DurableWorker(db, "lab", "node", "echo", "1",
                           {"echo": lambda payload, prior, key: payload}) as worker:
            processed = worker.run_once()
    """

    def __init__(
        self,
        db: Database,
        workspace: str,
        agent_id: str,
        workflow: str,
        version: str,
        handlers: Mapping[str, _Handler],
        lease_seconds: int = 15,
    ) -> None:
        if type(lease_seconds) is not int or not 1 <= lease_seconds <= 300:
            raise DurableError("INVALID_LEASE")
        self._handlers = dict(handlers)
        if not self._handlers or not all(callable(h) for h in self._handlers.values()):
            raise DurableError("INVALID_HANDLERS")
        for part in (workflow, version, *self._handlers):
            if not isinstance(part, str) or not re.fullmatch(
                r"[A-Za-z0-9_.-]{1,128}", part
            ):
                raise DurableError("INVALID_NAME")
        self._registry = Registry(db, workspace)
        self._agent_id = agent_id
        self._capability = f"{workflow}@{version}"
        self._lease = lease_seconds
        self._busy = Lock()
        # Scrapes may run concurrently with a handler or heartbeat. This
        # separate lock guards only fixed-size, local numeric observations.
        self._stats_lock = Lock()
        self._stats: dict[str, int | float] = {
            "claim_polls_total": 0,
            "claim_errors_total": 0,
            "claims_total": 0,
            "claim_latency_seconds": 0.0,
            "claim_latency_seconds_total": 0.0,
            "lease_losses_total": 0,
            "stale_owner_refusals_total": 0,
            "recovery_starts_total": 0,
            "recovery_start_seconds": 0.0,
            "recovery_start_seconds_total": 0.0,
        }
        self._registration: _Heartbeat | None = None

    def get_statistics(self) -> dict[str, int | float]:
        """Return a thread-safe snapshot for MetricsRegistry.register.

        Totals span this worker instance. Claim latency includes idle and
        failed polls. Recovery timing adds the authority's expiry-to-reclaim
        interval to local time from claim receipt to dispatch. The response
        transit time is unknown. Latest latency gauges start at zero.
        """
        with self._stats_lock:
            return self._stats.copy()

    def __enter__(self) -> DurableWorker:
        if self._registration is not None:
            raise DurableError("WORKER_BUSY")
        ttl = max(self._lease * 3, 30)
        token = self._registry.register(self._agent_id, [self._capability], ttl)
        self._identity = (self._registry.workspace, self._agent_id, token)
        try:
            self._registration = _Heartbeat(
                ttl, lambda: self._registry.renew(self._agent_id, token, ttl)
            )
        except BaseException:
            self._registry.withdraw(self._agent_id, token)
            raise
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        registration, self._registration = self._registration, None
        if registration is None:
            return
        try:
            registration.close()
        finally:
            self._registry.withdraw(self._agent_id, self._identity[2])

    def run_once(self) -> bool:
        """Return False on idle, True on a reported attempt, including errors.

        DurableError propagates on lost ownership or database failure. Never
        retry a finish locally, as its transaction may already have committed.
        """
        if not self._busy.acquire(blocking=False):
            raise DurableError("WORKER_BUSY")
        try:
            return self._attempt()
        finally:
            self._busy.release()

    def _task_call(self, operation: str, *args: object) -> Any:
        try:
            return self._registry.db.call(operation, *args)
        except DurableError as exc:
            if exc.code in ("STALE_LEASE", "STALE_AGENT", "STALE_TASK"):
                with self._stats_lock:
                    self._stats["stale_owner_refusals_total"] += 1
                    # A lost finish reply is ambiguous. Only explicit stale
                    # refusals prove loss of authority during completion.
                    if operation == "finish_task":
                        self._stats["lease_losses_total"] += 1
            raise

    def _attempt(self) -> bool:
        if self._registration is None:
            raise DurableError("WORKER_INACTIVE")
        self._registration.check()
        # Include both round trips in a conservative dispatch budget. A delayed
        # response can arrive after another worker has reclaimed the task.
        started = monotonic()
        claim = None
        failed = True
        try:
            claim = self._task_call(
                "claim_task",
                *self._identity,
                self._capability,
                self._lease,
                json.dumps(sorted(self._handlers)),
            )
            failed = False
        finally:
            received = monotonic()
            with self._stats_lock:
                self._stats["claim_polls_total"] += 1
                self._stats["claim_errors_total"] += int(failed)
                self._stats["claims_total"] += int(claim is not None)
                self._stats["claim_latency_seconds"] = received - started
                self._stats["claim_latency_seconds_total"] += received - started
        if claim is None:
            return False
        fence = (*self._identity, claim["task_id"], claim["generation"])
        handler = self._handlers.get(claim["name"])
        if handler is None:
            raise DurableError("UNKNOWN_HANDLER")
        deadline = started + self._lease

        lost = False

        def lose_lease() -> None:
            # A failed heartbeat is visible even if the handler is blocked.
            # Closing it raises the same error again on the owner thread.
            nonlocal lost
            with self._stats_lock:
                if not lost:
                    lost = True
                    self._stats["lease_losses_total"] += 1

        def renew() -> None:
            try:
                self._task_call("renew_task", *fence, self._lease)
            except DurableError:
                lose_lease()
                raise

        try:
            if monotonic() >= deadline:
                raise DurableError("STALE_LEASE")
            renew()
            renewal = _Heartbeat(self._lease, renew)
            try:
                self._registration.check()
                renewal.check()
                self._dispatch_start(claim.get("recovery_seconds"), received, deadline)
                outcome, output = _invoke(handler, claim)
            finally:
                renewal.close()
            self._registration.check()
        except DurableError:
            lose_lease()
            raise
        self._task_call("finish_task", *fence, outcome, output)
        return True

    def _dispatch_start(
        self, recovery: object, received: float, deadline: float
    ) -> None:
        with self._stats_lock:
            now = monotonic()
            if now >= deadline:
                raise DurableError("STALE_LEASE")
            # Older authorities omit the optional duration. Ordinary retries
            # have a generation greater than one but no expired lease.
            if (
                isinstance(recovery, (int, float))
                and not isinstance(recovery, bool)
                and 0 <= recovery <= timedelta.max.total_seconds()
            ):
                elapsed = recovery + (now - received)
                self._stats["recovery_starts_total"] += 1
                self._stats["recovery_start_seconds"] = elapsed
                self._stats["recovery_start_seconds_total"] += elapsed
