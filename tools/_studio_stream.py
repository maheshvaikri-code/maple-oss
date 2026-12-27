"""Bounded aggregate frames over an operator-authenticated Studio channel."""

from __future__ import annotations

import json
import re
from threading import TIMEOUT_MAX, Event
from time import monotonic
from typing import Callable

from maple._http_contract import decode_object
from maple.security.access_token import is_identifier
from tools._studio_control_metrics import _count, _decimal, _source_signals

_MAX_BYTES = 4096
_MAX_AGE_MS = 120_000
_MAX_BACKOFF = 8


def _binding(tenant: str, workspace: str, cluster: str) -> dict:
    if (
        not is_identifier(tenant)
        or not isinstance(workspace, str)
        or not re.fullmatch("[A-Za-z0-9_-]{1,100}", workspace)
        or not isinstance(cluster, str)
        or not re.fullmatch("[a-z][a-z0-9-]{0,31}", cluster)
    ):
        raise ValueError("Invalid Studio channel binding")
    return dict(tenant=tenant, workspace=workspace, cluster=cluster)


def _minimal(sample: dict) -> dict:
    # Match Monitor's source presence/status invariants before dropping metadata.
    _source_signals(sample)
    runtime = sample["runtime"]
    if runtime is not None:
        runtime = {
            key: _count(runtime.get(key))
            for key in ("queued", "active", "needs_reconciliation")
        }
    observe = sample["observe"]
    if observe is not None:
        if (
            type(observe.get("partial")) is not bool
            or not _count(observe.get("capacity"))
            or "tokens" not in observe
            or "cost_nusd" not in observe
        ):
            raise ValueError("Incomplete Studio telemetry")
        observe = dict(
            used=_count(observe.get("used")),
            capacity=observe["capacity"],
            errors=_count(observe.get("errors")),
            partial=observe["partial"],
            tokens=_decimal(observe["tokens"]),
            cost_nusd=_decimal(observe["cost_nusd"]),
        )
    return dict(
        at=_count(sample.get("at")),
        sources=[dict(name=s["name"], status=s["status"]) for s in sample["sources"]],
        runtime=runtime,
        nodes={} if sample["nodes"] is not None else None,
        observe=observe,
    )


def encode(sample: dict, tenant: str, workspace: str, cluster: str) -> bytes:
    """Allowlist monitor aggregates and encode one LF-terminated JSON frame."""
    frame = _binding(tenant, workspace, cluster)
    frame.update(_minimal(sample))
    line = json.dumps(frame, separators=(",", ":")).encode() + b"\n"
    if len(line) > _MAX_BYTES:
        raise ValueError("Oversized Studio frame")
    return line


def decode(line: bytes, tenant: str, workspace: str, cluster: str, now: int) -> dict:
    """Validate a single scoped frame. The receiving journal must check replay."""
    if (
        not isinstance(line, bytes)
        or len(line) > _MAX_BYTES
        or not line.endswith(b"\n")
        or b"\n" in line[:-1]
        or b"\r" in line
    ):
        raise ValueError("Invalid Studio frame boundary")
    frame = decode_object(line, max_depth=3)
    binding = _binding(tenant, workspace, cluster)
    if any(frame.pop(key, None) != value for key, value in binding.items()):
        raise ValueError("Unexpected Studio channel")
    sample = _minimal(frame)
    if frame != sample or not 0 <= _count(now) - sample["at"] <= _MAX_AGE_MS:
        raise ValueError("Unexpected Studio fields or sample time")
    return sample


def run(
    sample: Callable[[], dict],
    emit: Callable[[dict], None],
    stop: Event,
    interval: float,
    limit: int | None = None,
) -> int:
    """Sample immediately and serially. Limit counts attempts, return emissions.

    The interval is in seconds between starts. Callbacks own their I/O deadlines.
    Transient reads back off from completion. Never retry an ambiguous emission.
    """
    if (
        type(interval) not in (int, float)
        or not 0 < interval <= TIMEOUT_MAX / _MAX_BACKOFF
        or (limit is not None and (type(limit) is not int or limit < 0))
    ):
        raise ValueError("Invalid Studio sampling schedule")
    attempts = emitted = 0
    backoff = 1
    while not stop.is_set() and (limit is None or attempts < limit):
        started = monotonic()
        attempts += 1
        try:
            reading = sample()
        except (ConnectionError, TimeoutError):
            delay = interval * backoff
            backoff = min(_MAX_BACKOFF, backoff * 2)
        else:
            if stop.is_set():
                break
            emit(reading)
            emitted += 1
            backoff = 1
            delay = max(0.0, interval - (monotonic() - started))
        if attempts == limit or stop.wait(delay):
            break
    return emitted
