"""Host-owned campaign plans, reproducible manifests and offline checks."""

from __future__ import annotations

import argparse
import json
import re
from hashlib import sha256
from pathlib import Path
from time import time_ns
from typing import Any

from maple._http_contract import decode_object
from maple.autonomy.workflow import WorkflowContext
from maple.durable.graph_runtime import Deployment
from maple.observe.__main__ import _export, _private_bytes
from maple.observe._quality import compare_runs
from maple.observe.contract import _identifier, _integer
from maple.observe.ledger import _private_path
from maple.observe.transport import _MAX_BATCH
from tools._production_manifest import _read
from tools._production_tasks import triage_handlers, triage_manifest
from tools.observe_release_check import _read as read_batch
from tools.production_agent import manifest as answer_manifest

_APPS = {
    "triage": {"agent-harness", "mailbox", "a2a"},
    "answer": {"bot", "workspace", "web-network", "web-fleet"},
}
_FIELDS = {
    "schema",
    "tenant",
    "version",
    "profile",
    "applications",
    "workspaces",
    "minimum_completed",
}
_POLICY = {
    "producer",
    "dataset",
    "cases",
    "baseline",
    "minimum_bp",
    "maximum_drop_bp",
    "maximum_cost_nusd",
    "max_age_seconds",
}


def _unique(items: Any, limit: int) -> None:
    if (
        type(items) is not list
        or not 1 <= len(items) <= limit
        or any(type(item) is not str for item in items)
        or len(set(items)) != len(items)
    ):
        raise ValueError


def _validate(plan: dict[str, Any]) -> None:
    profile = plan["profile"]
    apps = _APPS[profile]
    fields = (
        _FIELDS if profile == "triage" else _FIELDS | {"endpoint", "model", "quality"}
    )
    if (
        plan.keys() != fields
        or type(plan["schema"]) is not int
        or plan["schema"] != 1
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", plan["tenant"])
        or not re.fullmatch(r"[A-Za-z0-9_.-]{1,79}", plan["version"])
    ):
        raise ValueError
    _integer(plan["minimum_completed"])
    _unique(plan["applications"], len(apps))
    _unique(plan["workspaces"], 64)
    if not plan["minimum_completed"] or not set(plan["applications"]) <= apps:
        raise ValueError
    # Workspace names become filenames, including on case-insensitive volumes.
    if len({ws.lower() for ws in plan["workspaces"]}) != len(plan["workspaces"]):
        raise ValueError
    if profile == "answer":
        policy = plan["quality"]
        if (
            type(policy) is not dict
            or policy.keys() != _POLICY
            or type(plan["endpoint"]) is not str
            or len(plan["endpoint"]) > 2048
        ):
            raise ValueError
        _unique(policy["cases"], _MAX_BATCH // 2)
        for key in (
            policy["producer"],
            policy["dataset"],
            policy["baseline"],
            plan["model"],
            *policy["cases"],
        ):
            _identifier(key)
        _integer(policy["minimum_bp"], 10000)
        _integer(policy["maximum_drop_bp"], 10000)
        _integer(policy["maximum_cost_nusd"])
        _integer(policy["max_age_seconds"], 365 * 86400)
        if not policy["max_age_seconds"]:
            raise ValueError


def _canonical(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def campaign(
    path: Path, *, prepare: bool
) -> tuple[dict[str, Any], list[Deployment], str]:
    """Validate every target and existing artifact before creating any files."""
    path = _private_path(path)
    plan = decode_object(_read(path), max_depth=4)
    _validate(plan)
    items = []
    missing = {}
    for ws in plan["workspaces"]:
        args = (plan["tenant"], ws, plan["version"])
        manifest = (
            triage_manifest(*args)
            if plan["profile"] == "triage"
            else answer_manifest(*args, plan["endpoint"], plan["model"])
        )
        item = Deployment(workspace=ws, **manifest["deployments"][0])
        items.append(item)
        target = path.with_name(ws + ".json")
        if path.name.lower() == target.name.lower():
            raise ValueError
        data = _canonical(manifest)
        try:
            if _read(target) != data:
                raise ValueError
        except FileNotFoundError:
            if not prepare:
                raise
            missing[target] = data
    for target, data in missing.items():
        _export(target, data)
    pin = sha256(
        _canonical([plan, [item.plan.fingerprint for item in items]])
    ).hexdigest()
    return plan, items, pin


def _triage(item: Deployment) -> None:
    handlers = triage_handlers(item)
    for text, queue in (
        ("invoice", "finance"),
        ("payment ACCESS", "security"),
        ("delivery", "general"),
        (" ", None),
    ):
        state = {"task": text, "evidence": "a" * 64}
        valid = handlers["validate"](WorkflowContext(state, "test", "validate"))
        if valid != {"valid": queue is not None}:
            raise ValueError
        if queue:
            ctx = WorkflowContext({**state, "valid": True}, "test", "classify")
            if handlers["classify"](ctx) != {"queue": queue}:
                raise ValueError


def verify(
    args: argparse.Namespace, plan: dict[str, Any], items: list[Deployment], pin: str
) -> dict[str, Any]:
    """Re-evaluate trusted evidence before opening a release transaction."""
    files = (args.key_file, args.baseline_file, args.candidate_file)
    if plan["profile"] == "triage":
        if any(files):
            raise ValueError
        for item in items:
            _triage(item)
        return {"passed": True, "cases": 4}
    if not all(files):
        raise ValueError
    policy = plan["quality"]
    source = argparse.Namespace(
        tenant=plan["tenant"],
        dataset=policy["dataset"],
        producer=policy["producer"],
        case=policy["cases"],
    )
    key = _private_bytes(args.key_file, 32)
    before = read_batch(source, policy["baseline"], args.baseline_file, key)
    after = read_batch(source, pin, args.candidate_file, key)
    now = time_ns() // 1_000_000
    for batch in (before, after):
        for pair in batch["samples"].values():
            for event in pair:
                if (
                    not 0
                    <= now - event.timestamp_ms
                    <= policy["max_age_seconds"] * 1000
                ):
                    raise ValueError
                if batch is after and event.model != plan["model"]:
                    raise ValueError
    return compare_runs(
        before,
        after,
        tenant=source.tenant,
        dataset=source.dataset,
        cases=tuple(source.case),
        minimum_bp=policy["minimum_bp"],
        maximum_drop_bp=policy["maximum_drop_bp"],
        maximum_cost_nusd=policy["maximum_cost_nusd"],
    )
