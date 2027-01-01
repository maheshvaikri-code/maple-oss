"""Payload-free health signals for registered deployments (ADR 289)."""

from __future__ import annotations

from typing import Any, Mapping

_FIELDS = (
    "queued",
    "running",
    "waiting",
    "failed",
    "uncertain",
    "expired",
    "oldest_seconds",
    "completed",
)
_STALLED_SECONDS = 300


def _count(value: object) -> bool:
    return type(value) is int and 0 <= value < 2**63


def alerts(status: Mapping[str, Any]) -> list[str]:
    """Return actionable codes. Older authorities never imply zero backlog."""
    codes = []
    workers = status.get("workers")
    health = status.get("health")
    if _count(workers) and workers == 0:
        codes.append("NO_LIVE_WORKER")
    if (
        not _count(workers)
        or not isinstance(health, dict)
        or not all(_count(health.get(key)) for key in _FIELDS)
        or (not health["queued"] and health["oldest_seconds"])
    ):
        return ["HEALTH_UNKNOWN", *codes]
    for key, code in (
        ("expired", "LEASE_EXPIRED"),
        ("uncertain", "RECONCILIATION_REQUIRED"),
        ("failed", "RUN_FAILED"),
        ("waiting", "APPROVAL_WAITING"),
    ):
        if health[key]:
            codes.append(code)
    if health["oldest_seconds"] >= _STALLED_SECONDS:
        codes.append("QUEUE_STALLED")
    return codes


def report(status: Mapping[str, Any]) -> dict[str, Any]:
    """Allowlist monitoring fields, excluding release history and identifiers."""
    codes = alerts(status)
    if "HEALTH_UNKNOWN" in codes or type(status.get("active")) is not bool:
        return {
            "alerts": codes if "HEALTH_UNKNOWN" in codes else ["HEALTH_UNKNOWN", *codes]
        }
    return {
        "alerts": codes,
        "active": status["active"],
        "workers": status["workers"],
        "health": {key: status["health"][key] for key in _FIELDS},
    }
