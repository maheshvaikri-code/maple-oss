"""Project Studio monitor samples into aggregate-only fleet observations."""

from __future__ import annotations

import re

_MINUTE_MS = 60_000
_DAY = 1440
_BP = 10_000
_FIELDS = ("at", "healthy", "queued", "active", "errors", "tokens", "cost_nusd")


def _count(value: object) -> int:
    if type(value) is not int or not 0 <= value < 2**53:
        raise ValueError("Expected an exact nonnegative Studio count")
    return value


def validate_rules(rules: dict) -> None:
    """Reject invalid thresholds before sampling or serving a cluster."""
    if not isinstance(rules, dict) or rules.keys() != {
        "queue",
        "errors",
        "capacity",
        "slo_bp",
        "sla_bp",
    }:
        raise ValueError("Expected Studio queue, errors, capacity, slo_bp and sla_bp")
    if (
        not all(_count(v) for v in rules.values())
        or rules["capacity"] > 100
        or not rules["sla_bp"] <= rules["slo_bp"] <= _BP
    ):
        raise ValueError("Invalid Studio thresholds or availability targets")


def _decimal(value: object) -> str | None:
    if value is None or (isinstance(value, str) and re.fullmatch("[0-9]+", value)):
        return value
    raise ValueError("Expected unsigned decimal Studio usage")


def _source_signals(sample: dict) -> dict[str, str]:
    if not isinstance(sample, dict) or not isinstance(sample.get("sources"), list):
        raise ValueError("Missing Studio sources")
    sources = {
        s["name"]: s.get("status")
        for s in sample["sources"]
        if isinstance(s, dict) and isinstance(s.get("name"), str)
    }
    if len(sample["sources"]) != 3 or sources.keys() != {
        "runtime",
        "policy",
        "observe",
    }:
        raise ValueError("Invalid Studio sources")
    signals: dict[str, str] = {}
    for name, field in (
        ("runtime", "runtime"),
        ("policy", "nodes"),
        ("observe", "observe"),
    ):
        status = sources[name]
        if status in ("ok", "recovered") and isinstance(sample.get(field), dict):
            continue
        if field not in sample or sample[field] is not None:
            raise ValueError("Inconsistent Studio source")
        if status == "disabled" and name == "observe":
            signals["observe.unavailable"] = "unknown"
        elif status == "unavailable":
            signals[name + ".unavailable"] = (
                "warning" if name == "observe" else "critical"
            )
        else:
            raise ValueError("Invalid Studio source status")

    return signals


def project(sample: dict, rules: dict) -> tuple[dict, dict]:
    """Emit active and unknown signals. Omission means confirmed clear."""
    validate_rules(rules)
    signals = _source_signals(sample)
    runtime, observe = sample["runtime"], sample["observe"]
    point: dict = dict.fromkeys(_FIELDS)
    point.update(
        at=_count(sample.get("at")),
        healthy=runtime is not None and sample["nodes"] is not None,
    )
    if runtime is None:
        signals.update(
            dict.fromkeys(
                ("runtime.no_workers", "runtime.reconciliation", "runtime.queue"),
                "unknown",
            )
        )
    else:
        queued, active = _count(runtime.get("queued")), _count(runtime.get("active"))
        point.update(queued=queued, active=active)
        if queued and not active:
            signals["runtime.no_workers"] = "critical"
        if _count(runtime.get("needs_reconciliation")):
            signals["runtime.reconciliation"] = "critical"
        if queued >= rules["queue"]:
            signals["runtime.queue"] = "warning"

    if observe is None:
        signals.update({"observe.errors": "unknown", "observe.capacity": "unknown"})
    else:
        used, capacity = _count(observe.get("used")), _count(observe.get("capacity"))
        partial = observe.get("partial", False)
        if not capacity or type(partial) is not bool:
            raise ValueError("Invalid Observe capacity or completeness")
        if used * 100 >= rules["capacity"] * capacity:
            signals["observe.capacity"] = "critical" if used >= capacity else "warning"
        errors = _count(observe.get("errors"))
        if not partial:
            point.update(
                errors=errors,
                tokens=_decimal(observe.get("tokens")),
                cost_nusd=_decimal(observe.get("cost_nusd")),
            )
        # Even a pruned window proves a breach if retained errors suffice.
        if errors >= rules["errors"]:
            signals["observe.errors"] = "warning"
        elif partial:
            signals["observe.errors"] = "unknown"
    return point, signals


def _timestamp(point: dict) -> int:
    if (
        not isinstance(point, dict)
        or point.keys() != set(_FIELDS)
        or type(point["healthy"]) is not bool
    ):
        raise ValueError("Invalid Studio observation")
    for key in ("queued", "active", "errors"):
        if point[key] is not None:
            _count(point[key])
    for key in ("tokens", "cost_nusd"):
        _decimal(point[key])
    return _count(point["at"])


def analytics(points: list[dict], rules: dict, now: int) -> dict:
    """Score latest sampled UTC minutes and retain hourly snapshots without summing usage."""
    validate_rules(rules)
    current = _count(now) // _MINUTE_MS
    if not isinstance(points, list):
        raise ValueError("Expected Studio observations")
    minutes: dict[int, dict] = {}
    for point in points:
        at = _timestamp(point)
        minute = at // _MINUTE_MS
        if (
            at <= now
            and minute > current - _DAY
            and (minute not in minutes or at >= minutes[minute]["at"])
        ):
            minutes[minute] = point

    hours = {minute // 60: minutes[minute] for minute in sorted(minutes)}
    count = len(minutes)
    healthy = sum(point["healthy"] for point in minutes.values())

    def status(target: int) -> str:
        if not count:
            return "unknown"
        return "met" if healthy * _BP >= count * target else "breached"

    budget = (healthy * _BP - count * rules["slo_bp"]) * _MINUTE_MS // _BP
    return dict(
        samples=count,
        missing=_DAY - count,
        availability_bp=healthy * _BP // count if count else None,
        budget_ms=budget if count else None,
        slo=status(rules["slo_bp"]),
        sla=status(rules["sla_bp"]),
        history=list(hours.values())[-24:],
    )
