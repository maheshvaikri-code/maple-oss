# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Bounded, payload-free telemetry for local operations hosts."""

from __future__ import annotations

import json
import os
import re
import secrets
import stat
from collections import Counter, deque
from pathlib import Path
from threading import Lock
from typing import Any, Callable

_COMPONENTS = {
    "run",
    "designer",
    "web",
    "connect",
    "agent",
    "workflow",
    "bot",
    "harness",
}
_FIELDS = {
    "request_id",
    "trace_id",
    "component",
    "status",
    "duration_ms",
    "timestamp_ms",
}


def validate_event(event: dict) -> dict:
    """Copy and check every field before touching any telemetry backend."""
    if type(event) is not dict or len(event) != len(_FIELDS):
        raise ValueError("invalid event shape")
    data = event.copy()
    if any(type(k) is not str for k in data) or data.keys() != _FIELDS:
        raise ValueError("invalid event fields")
    for key in ("request_id", "trace_id"):
        value = data[key]
        if (
            type(value) is not str
            or not re.fullmatch("[0-9a-f]{32}", value)
            or value == "0" * 32
        ):
            raise ValueError("invalid correlation ID")
    component = data["component"]
    if type(component) is not str or component not in _COMPONENTS:
        raise ValueError("invalid component")
    for key in ("status", "duration_ms", "timestamp_ms"):
        if type(data[key]) is not int or not 0 <= data[key] < 2**63:
            raise ValueError("invalid numeric field")
    if not 100 <= data["status"] <= 599:
        raise ValueError("invalid HTTP status")
    return data


def _trace(tracer: Any, data: dict) -> None:
    # Host supplies the optional OTel API. Isolate from ambient caller context.
    from opentelemetry import trace

    parent = trace.SpanContext(
        trace_id=int(data["trace_id"], 16),
        span_id=secrets.randbits(64) or 1,
        is_remote=False,
        trace_flags=trace.TraceFlags(trace.TraceFlags.SAMPLED),
    )
    local = trace.NonRecordingSpan(parent)
    context = trace.set_span_in_context(local, trace.Context())
    start = data["timestamp_ms"] * 1_000_000
    span = tracer.start_span(
        "maple." + data["component"],
        context=context,
        start_time=start,
        attributes={
            "maple.request_id": data["request_id"],
            "http.response.status_code": data["status"],
        },
    )
    try:
        if data["status"] >= 500:
            span.set_status(trace.StatusCode.ERROR)
    finally:
        span.end(end_time=start + data["duration_ms"] * 1_000_000)


class Recorder:
    """Thread-safe history and lifetime counters. Host callbacks must be
    thread-safe and return promptly. Export failures are counted once.
    """

    def __init__(
        self,
        capacity: int = 1024,
        sink: Callable[[str], None] | None = None,
        tracer: Any = None,
    ) -> None:
        if type(capacity) is not int or capacity <= 0:
            raise ValueError("capacity must be positive")
        self._lock = Lock()
        self._history: deque[dict] = deque(maxlen=capacity)
        self._requests: Counter[tuple[str, int]] = Counter()
        self._elapsed: Counter[str] = Counter()
        self._errors = {"sink": 0, "trace": 0}
        self._sink = sink
        self._tracer = tracer
        self._tenant: str | None = None

    def _bind(self, tenant: str) -> None:
        """Do not relabel another tenant's or pre-existing anonymous records."""
        with self._lock:
            if self._tenant is None and not self._history:
                self._tenant = tenant
            if self._tenant != tenant:
                raise ValueError("recorder tenant mismatch")

    def record(self, event: dict) -> None:
        """Record an ADR 218 event. Invalid inputs raise ValueError."""
        data = validate_event(event)
        component = data["component"]
        with self._lock:
            self._history.append(data)
            self._requests[component, data["status"]] += 1
            self._elapsed[component] += data["duration_ms"]

        # Never hold the history lock while calling host code. Never log
        # exporter exceptions, which can contain connection credentials.
        if self._sink is not None:
            try:
                self._sink(json.dumps(data, separators=(",", ":")))
            except Exception:
                with self._lock:
                    self._errors["sink"] += 1
        if self._tracer is not None:
            try:
                _trace(self._tracer, data)
            except Exception:
                with self._lock:
                    self._errors["trace"] += 1

    def snapshot(self) -> list[dict]:
        """Return independent copies in insertion order, oldest first."""
        with self._lock:
            return [event.copy() for event in self._history]

    def prometheus(self) -> str:
        """Export cumulative counts with only fixed, bounded dimensions."""
        with self._lock:
            counts = self._requests.copy()
            elapsed = self._elapsed.copy()
            errors = self._errors.copy()
        lines = ["# TYPE maple_operations_requests_total counter"]
        for (component, status), count in sorted(counts.items()):
            lines.append(
                f'maple_operations_requests_total{{component="{component}",'
                f'status="{status}"}} {count}'
            )
        lines.append("# TYPE maple_operations_duration_seconds_total counter")
        for component, ms in sorted(elapsed.items()):
            lines.append(
                "maple_operations_duration_seconds_total"
                f'{{component="{component}"}} '
                f"{ms // 1000}.{ms % 1000:03d}"
            )
        for name, total in errors.items():
            metric = f"maple_operations_{name}_errors_total"
            lines.extend([f"# TYPE {metric} counter", f"{metric} {total}"])
        return "\n".join(lines) + "\n"


class RotatingJSONL:
    """Thread-safe Recorder sink. Reserve a private local directory and
    one writer instance per path across all processes. Keep at most
    backups + 1 files of max_bytes each. Rotation is not crash-atomic.
    """

    def __init__(
        self, path: Path, max_bytes: int = 1_048_576, backups: int = 3
    ) -> None:
        if type(max_bytes) is not int or max_bytes <= 0:
            raise ValueError("invalid byte limit")
        if type(backups) is not int or not 1 <= backups <= 100:
            raise ValueError("invalid backup count")
        self._path = path
        self._max_bytes = max_bytes
        self._backups = backups
        self._lock = Lock()

    def __call__(self, line: str) -> None:
        """Append one compact JSON record, propagating I/O errors."""
        payload = (line + "\n").encode("utf-8")
        if len(payload) > self._max_bytes or "\n" in line or "\r" in line:
            raise ValueError("invalid JSONL record")
        with self._lock:
            try:
                info = self._path.lstat()
            except FileNotFoundError:
                info = None
            if info is not None:
                if (
                    not stat.S_ISREG(info.st_mode)
                    or info.st_nlink != 1
                    or (os.name == "posix" and info.st_mode & 0o077)
                ):
                    raise ValueError("unsafe telemetry file")
                if info.st_size + len(payload) > self._max_bytes:
                    self._rotate()
            flags = os.O_WRONLY | os.O_CREAT | os.O_APPEND
            flags |= getattr(os, "O_NOFOLLOW", 0)
            fd = os.open(self._path, flags, 0o600)
            with os.fdopen(fd, "ab") as stream:
                stream.write(payload)

    def _rotate(self) -> None:
        for index in range(self._backups, 0, -1):
            source = self._path
            if index > 1:
                source = Path(f"{self._path}.{index - 1}")
            try:
                source.replace(f"{self._path}.{index}")
            except FileNotFoundError:
                if index == 1:
                    raise
