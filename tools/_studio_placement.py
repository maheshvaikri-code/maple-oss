"""Pure bounded wave placement for the private orchestration exercise."""

from __future__ import annotations

import re
from collections import Counter
from copy import deepcopy

_NAME = re.compile("[a-z][a-z0-9_]{0,23}")
_JOB = {"id", "tenant", "skill", "value"}
_RECORD = _JOB | {"status", "attempt", "host"}


def _fields(row: dict, fields: set[str]) -> None:
    if type(row) is not dict or len(row) != len(fields) or row.keys() != fields:
        raise ValueError("wrong placement record fields")


def _integer(value: int, low: int, high: int) -> None:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("placement integer outside permitted range")


def _name(value: str) -> None:
    if type(value) is not str or not _NAME.fullmatch(value):
        raise ValueError("invalid placement identifier")


def _group(row: dict, quotas: dict) -> tuple[str, str]:
    tenant, skill = row["tenant"], row["skill"]
    _name(tenant)
    if tenant not in quotas or skill not in ("square", "double"):
        raise ValueError("unknown placement tenant or skill")
    return tenant, skill


def _check(policy: dict, jobs: list[dict], *, saved: bool) -> None:
    _fields(policy, {"hosts", "quotas", "attempts"})
    _integer(policy["attempts"], 1, 3)
    hosts, quotas = policy["hosts"], policy["quotas"]
    for table in hosts, quotas:
        if type(table) is not dict or not 1 <= len(table) <= 16:
            raise ValueError("invalid placement pool size")
        for name in table:
            _name(name)
    for quota in quotas.values():
        _integer(quota, 1, 32)
    for host in hosts.values():
        _fields(host, {"tenant", "skill", "slots"})
        _group(host, quotas)
        _integer(host["slots"], 1, 8)
    if type(jobs) is not list or len(jobs) > 256:
        raise ValueError("invalid job list")
    seen = set()
    for job in jobs:
        _fields(job, _RECORD if saved else _JOB)
        _name(job["id"])
        if job["id"] in seen:
            raise ValueError("duplicate job identifier")
        seen.add(job["id"])
        _group(job, quotas)
        _integer(job["value"], 0, 999)


def _subset(names: list[str], hosts: dict) -> set[str]:
    if type(names) is not list or len(names) > len(hosts):
        raise ValueError("invalid host list")
    for name in names:
        _name(name)
    subset = set(names)
    if len(subset) != len(names) or not subset <= hosts.keys():
        raise ValueError("duplicate or unknown host")
    return subset


def _validate_wave(policy: dict, jobs: list[dict], blocked: set[str]) -> set[str]:
    hosts, quotas, limit = policy["hosts"], policy["quotas"], policy["attempts"]
    running = set()
    loads: Counter[str] = Counter()
    tenants: Counter[str] = Counter()
    # Every failed attempt consumes one slot on a permanently lost host.
    lost = Counter(_group(hosts[h], quotas) for h in blocked)
    capacity: Counter[tuple[str, str]] = Counter()
    for name in blocked:
        group = _group(hosts[name], quotas)
        capacity[group] += min(hosts[name]["slots"], quotas[group[0]])
    failures: Counter[tuple[str, str]] = Counter()
    for job in jobs:
        status, attempt, name = job["status"], job["attempt"], job["host"]
        _integer(attempt, 0, limit)
        if status not in ("queued", "running", "done", "failed") or (
            (status == "queued" and attempt == limit)
            or (status != "queued" and not attempt)
            or (status == "failed" and attempt != limit)
        ):
            raise ValueError("invalid job status or attempt")
        group = _group(job, quotas)
        failed = attempt - int(status in ("running", "done"))
        failures[group] += failed
        if failed > lost[group] or failures[group] > capacity[group]:
            raise ValueError("attempts inconsistent with quarantine")
        if status != "running":
            if name is not None:
                raise ValueError("inactive job holds host")
            continue
        _name(name)
        if name not in hosts or name in blocked or _group(hosts[name], quotas) != group:
            raise ValueError("invalid running host")
        loads[name] += 1
        tenants[group[0]] += 1
        if loads[name] > hosts[name]["slots"] or tenants[group[0]] > quotas[group[0]]:
            raise ValueError("running wave exceeds capacity")
        running.add(job["id"])
    if any(failures[g] < count for g, count in lost.items()):
        raise ValueError("quarantine without failed attempts")
    return running


def initial(policy: dict, jobs: list[dict]) -> dict:
    """Validate a pool and queue independent job records in input order."""
    _check(policy, jobs, saved=False)
    return {
        "policy": deepcopy(policy),
        "jobs": [dict(job, status="queued", attempt=0, host=None) for job in jobs],
        "quarantine": [],
    }


def advance(state: dict, healthy: list[str], results: dict[str, bool]) -> dict:
    """Settle one revision's entire wave and place the next. Caller fences revisions."""
    _fields(state, {"policy", "jobs", "quarantine"})
    policy, jobs = state["policy"], state["jobs"]
    _check(policy, jobs, saved=True)
    hosts = policy["hosts"]
    blocked = _subset(state["quarantine"], hosts)
    admitted = _subset(healthy, hosts)
    running = _validate_wave(policy, jobs, blocked)
    if (
        type(results) is not dict
        or len(results) > len(running)
        or not results.keys() <= running
        or any(type(ok) is not bool for ok in results.values())
    ):
        raise ValueError("expected boolean results for running jobs only")

    updated = [job.copy() for job in jobs]
    for job in updated:
        if job["status"] != "running":
            continue
        if results.get(job["id"], False):
            job["status"] = "done"
        else:
            blocked.add(job["host"])
            job["status"] = (
                "failed" if job["attempt"] == policy["attempts"] else "queued"
            )
        job["host"] = None

    loads: Counter[str] = Counter()
    tenants: Counter[str] = Counter()
    available = admitted - blocked
    quotas = policy["quotas"]
    for job in updated:
        tenant = job["tenant"]
        if job["status"] != "queued" or tenants[tenant] >= quotas[tenant]:
            continue
        group = _group(job, quotas)
        candidates = [
            name
            for name in available
            if loads[name] < hosts[name]["slots"]
            and _group(hosts[name], quotas) == group
        ]
        if not candidates:
            continue
        name = min(candidates, key=lambda h: (loads[h], h))
        job.update(host=name, status="running", attempt=job["attempt"] + 1)
        loads[name] += 1
        tenants[tenant] += 1
    return {"policy": deepcopy(policy), "jobs": updated, "quarantine": sorted(blocked)}
