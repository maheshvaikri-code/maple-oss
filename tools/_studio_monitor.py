"""Bounded, read-only Studio operations samples and process-local incidents."""

from __future__ import annotations

import re
from collections import deque
from concurrent.futures import Future, ThreadPoolExecutor, wait
from copy import deepcopy
from dataclasses import dataclass
from secrets import randbelow
from threading import Lock
from time import monotonic, sleep, time
from typing import Callable

from maple.durable import Database, DurableError
from maple.security._authority import PolicyAuthority

_BUDGET = 3.0
_ESCALATE = 60
_STATES = (
    "queued",
    "running",
    "awaiting_approval",
    "needs_reconciliation",
    "failed",
    "succeeded",
    "cancelled",
)


def _counts(*values: object) -> None:
    if any(type(v) is not int or not 0 <= v < 2**53 for v in values):
        raise ValueError("Invalid or inexact count")


def _runtime(database: Database, workspace: str) -> dict:
    """Aggregate both tables at one database time, without fetching individual runs."""
    with database._transaction() as cur:
        cur.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        cur.execute(
            """SELECT count(agent_id), count(agent_id) FILTER
                   (WHERE expires_at>transaction_timestamp())
                   FROM maple_v1.agents WHERE workspace=%s""",
            (workspace,),
        )
        agents, active = cur.fetchone()
        cur.execute(
            """SELECT state,count(state) FROM maple_v1.runs
                        WHERE workspace=%s GROUP BY state""",
            (workspace,),
        )
        runs = dict.fromkeys(_STATES, 0)
        for state, count in cur.fetchall():
            if state not in runs:
                raise ValueError("Unknown runtime state")
            runs[state] = count
        _counts(agents, active, *runs.values())
        return dict(agents=agents, active=active, **runs)


def _transient(exc: Exception) -> bool:
    # Unavailable also wraps credential and certificate failures. Only retry
    # with specific evidence of a broken connection or a concurrency conflict.
    if isinstance(exc, (ConnectionError, TimeoutError)):
        return True
    if not isinstance(exc, DurableError) or exc.code not in (
        "DATABASE_ERROR",
        "DATABASE_UNAVAILABLE",
    ):
        return False
    cause = exc.__context__
    if cause and cause.args and isinstance(cause.args[0], dict):
        return cause.args[0].get("C") in ("40001", "40P01", "55P03", "57P03")
    return isinstance(cause, (ConnectionError, TimeoutError)) or isinstance(
        getattr(cause, "__cause__", None), (ConnectionError, TimeoutError)
    )


def _read(fn: Callable[[int], dict], at: int) -> tuple[dict | None, int, int]:
    started = monotonic()
    for attempt in range(2):
        try:
            result = fn(at)
            return result, attempt, int((monotonic() - started) * 1000)
        except Exception as exc:
            # The untrusted dependency boundary returns only status, never details.
            if attempt or not _transient(exc) or monotonic() - started >= _BUDGET / 2:
                break
            sleep((25 + randbelow(26)) / 1000)
    return None, attempt, int((monotonic() - started) * 1000)


@dataclass
class _Source:
    name: str
    read: Callable[[int], dict] | None
    pending: Future[tuple[dict | None, int, int]] | None = None
    failures: int = 0
    due: float = 0

    def start(self, pool: ThreadPoolExecutor, at: int) -> bool:
        if (
            not self.read
            or monotonic() < self.due
            or (self.pending and not self.pending.done())
        ):
            return False
        self.pending = pool.submit(_read, self.read, at)
        return True

    def finish(self, started: bool) -> tuple[dict | None, dict]:
        value = None
        status = "unavailable" if self.read else "disabled"
        retries = 0
        latency = None
        if started and self.pending:
            if self.pending.done():
                value, retries, latency = self.pending.result()
                self.pending = None
            if value is None:
                self.failures = min(self.failures + 1, 5)
                self.due = monotonic() + min(60, 5 * 2 ** (self.failures - 1))
            else:
                status = "recovered" if self.failures or retries else "ok"
                self.failures = 0
                self.due = 0
        return value, dict(
            name=self.name, status=status, latency_ms=latency, retries=retries
        )


class Monitor:
    """One instance per authenticated Studio scope. Call close when stopping."""

    def __init__(
        self,
        runtime: Database,
        reporting: Database,
        tenant: str,
        workspace: str,
        observe: Callable[[int], dict] | None = None,
    ) -> None:
        if not isinstance(workspace, str) or not re.fullmatch(
            "[A-Za-z0-9_-]{1,100}", workspace
        ):
            raise ValueError("Invalid Studio workspace")
        authority = PolicyAuthority(reporting, tenant=tenant)

        def policy(_: int) -> dict:
            nodes = authority.report()
            if len(nodes) > 1000:
                raise ValueError("Too many reporting nodes")
            for decisions in nodes.values():
                _counts(decisions["allowed"], decisions["denied"])
            return nodes

        def telemetry(at: int) -> dict:
            if observe is None:
                raise ValueError("Missing Observe source")
            data = observe(at)
            _counts(data["errors"], data["used"], data["capacity"])
            if not data["capacity"]:
                raise ValueError("Invalid Observe capacity")
            return data

        self._sources = (
            _Source("runtime", lambda _: _runtime(runtime, workspace)),
            _Source("policy", policy),
            _Source("observe", telemetry if observe is not None else None),
        )
        self._pool = ThreadPoolExecutor(
            max_workers=len(self._sources), thread_name_prefix="studio-monitor"
        )
        self._lock = Lock()
        self._active: dict[str, tuple[float, dict]] = {}
        self._resolved: deque[dict] = deque(maxlen=20)
        self._complete = 0.0
        self._last: dict = {}
        self._closed = False

    def close(self) -> None:
        with self._lock:
            self._closed = True
            self._pool.shutdown(wait=True)

    def sample(self) -> dict:
        requested = monotonic()
        with self._lock:
            if self._closed:
                raise ValueError("Monitor closed")
            if self._last and requested < self._complete:
                return deepcopy(self._last)
            at = int(time() * 1000)
            started = [source.start(self._pool, at) for source in self._sources]
            wait(
                [
                    s.pending
                    for s, reading in zip(self._sources, started)
                    if reading and s.pending
                ],
                timeout=_BUDGET,
            )
            values = {}
            sources = []
            for source, reading in zip(self._sources, started):
                value, report = source.finish(reading)
                values[source.name] = value
                sources.append(report)
                self._incident(
                    at,
                    source.name + ".unavailable",
                    report["status"] == "unavailable",
                    source.name.capitalize() + " monitoring unavailable",
                    "Check connectivity, reader permissions and source configuration.",
                )
            self._evaluate(at, values["runtime"], values["observe"])
            open_alerts = sorted(
                (row for _, row in self._active.values()),
                key=lambda row: row["severity"],
            )
            self._last = dict(
                at=at,
                runtime=values["runtime"],
                nodes=values["policy"],
                observe=values["observe"],
                sources=sources,
                incidents=open_alerts + list(self._resolved),
            )
            self._complete = monotonic()
            return deepcopy(self._last)

    def _incident(
        self,
        at: int,
        code: str,
        breach: bool,
        summary: str,
        action: str,
        *,
        critical: bool = False,
    ) -> None:
        if not breach:
            if code in self._active:
                _, ended = self._active.pop(code)
                self._resolved.appendleft(
                    dict(
                        ended,
                        severity="resolved",
                        last_ms=at,
                        action="Verify recovery on the next sample.",
                    )
                )
            return
        now = monotonic()
        start, prior = self._active.get(code, (now, {}))
        severity = "critical" if critical or now - start >= _ESCALATE else "warning"
        self._active[code] = (
            start,
            dict(
                code=code,
                severity=severity,
                first_ms=prior.get("first_ms", at),
                last_ms=at,
                summary=summary,
                action=action,
            ),
        )

    def _evaluate(self, at: int, runtime: dict | None, observe: dict | None) -> None:
        # Preserve the last confirmed condition across gaps in its source.
        if runtime is not None:
            self._incident(
                at,
                "runtime.queue",
                runtime["queued"] > 0 and not runtime["active"],
                "Queued runs without active registrations",
                "Check compatible workers and scheduled start times.",
                critical=True,
            )
            self._incident(
                at,
                "runtime.reconciliation",
                runtime["needs_reconciliation"] > 0,
                "Runs require reconciliation",
                "Inspect execution receipts before resuming work.",
                critical=True,
            )
            self._incident(
                at,
                "runtime.failed",
                runtime["failed"] > 0,
                "Failed runs retained",
                "Review failed steps and confirm side effects before retrying.",
            )
            self._incident(
                at,
                "runtime.expired",
                runtime["agents"] > runtime["active"],
                "Expired agent leases",
                "Check heartbeat delivery and worker availability.",
            )
        if observe is not None:
            if observe["errors"] or not observe.get("partial", False):
                self._incident(
                    at,
                    "observe.errors",
                    observe["errors"] > 0,
                    "Errors in the last 15 minutes",
                    "Inspect error traces and affected producers.",
                )
            self._incident(
                at,
                "observe.capacity",
                observe["used"] * 5 >= observe["capacity"] * 4,
                "Observe storage at least 80% full",
                "Review retention and archive requirements before reclaiming space.",
                critical=observe["used"] >= observe["capacity"],
            )
