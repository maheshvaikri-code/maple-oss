# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Inspection-only history v1. No workflow registry, hooks or storage access.

The trusted exporter verifies source, tenant ownership and disclosure safety
of identifiers and selected values. A name filter cannot classify arbitrary
text. Authenticate the file separately: SHA-256 detects damage, not forgery.
The closed canonical format rejects extra fields; changes require a new version.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from typing import Any

from maple.autonomy.workflow import END, WorkflowCheckpoint

_Record = dict[str, Any]
_FORMAT = "maple.workflow.history.v1"
_MAX_BYTES = 1 << 20
_MAX_FRAMES = 1024
_MAX_NODES = 100_000
_FRAME_KEYS = {
    "state",
    "status",
    "completed_nodes",
    "next_node",
    "step_count",
    "version",
    "updated_at",
}
_NATIVE_KEYS = _FRAME_KEYS | {
    "run_id",
    "workflow_name",
    "created_at",
    "interrupt_payload",
    "error",
    "retry_counts",
    "retry_after",
    "branch_retry_counts",
    "branch_retry_after",
}
_PRIVATE = re.compile(
    "secret|token|credential|password|passwd|authorization|cookie|prompt|error|"
    "decision|metadata|private|apikey|accesskey|authkey|passphrase|bearer|signature|"
    "sessionkey|sessionid|connectionstring|dsn|^auth$|pwd|keymaterial|authheader"
)


def _encode(value: object) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()


def _identifier(value: Any) -> str:
    if type(value) is not str or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
        raise ValueError("Invalid history identifier")
    return value


def _policy(tenant: str, fields: tuple[str, ...]) -> None:
    _identifier(tenant)
    if type(fields) is not tuple or len(fields) > 64:
        raise ValueError("Expected a tuple of at most 64 approved fields")
    for name in fields:
        if (
            type(name) is not str
            or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]{0,127}", name)
            or _PRIVATE.search(re.sub("[-_]", "", name.lower()))
        ):
            raise ValueError("Invalid or sensitive history field")
    if len(set(fields)) != len(fields):
        raise ValueError("Duplicate history field")


def _scalar(value: Any) -> Any:
    if value is None or type(value) is bool:
        return value
    if type(value) is int and -(2**63) <= value < 2**63:
        return value
    if type(value) is float and math.isfinite(value):
        return value
    if (
        type(value) is str
        and len(value) <= 1024
        and "\0" not in value
        and len(value.encode()) <= 1024
    ):
        return value
    raise ValueError("Expected a bounded scalar history value")


def _timestamp(value: Any) -> None:
    if type(value) not in (int, float) or not 0 <= value < 253402300800:
        raise ValueError("Invalid history timestamp")


def _transition(previous: _Record, frame: _Record) -> None:
    completed = previous["completed_nodes"]
    added = frame["completed_nodes"][len(completed) :]
    delta = frame["step_count"] - previous["step_count"]
    if (
        frame["version"] != previous["version"] + 1
        or frame["updated_at"] < previous["updated_at"]
        or previous["status"] in ("completed", "failed")
        or (
            previous["status"] == "interrupted"
            and (delta or frame["status"] != "running")
        )
    ):
        raise ValueError("History is not a contiguous ordered segment")
    if delta == 0:
        if (
            frame["completed_nodes"] != completed
            or frame["next_node"] != previous["next_node"]
            or _encode(frame["state"]) != _encode(previous["state"])
        ):
            raise ValueError("History changed without a committed step")
    elif (
        delta != 1
        or len(added) > 65
        or len(added) != len(set(added))
        or (
            len(added) > 1
            and (frame["status"] != "running" or frame["next_node"] in added)
        )
        or frame["status"] not in ("running", "completed")
        or frame["completed_nodes"][: len(completed) + 1]
        != [*completed, previous["next_node"]]
    ):
        raise ValueError("Inconsistent committed step")


def _validate(doc: _Record, fields: tuple[str, ...]) -> None:
    _identifier(doc["workflow"])
    _identifier(doc["source"])
    provenance = doc["provenance"]
    if (
        type(provenance) is not dict
        or provenance.keys() != {"created_at", "run_sha256"}
        or type(provenance["run_sha256"]) is not str
        or not re.fullmatch("[0-9a-f]{64}", provenance["run_sha256"])
    ):
        raise ValueError("Invalid history provenance")
    _timestamp(provenance["created_at"])
    frames = doc["frames"]
    if type(frames) is not list or not 1 <= len(frames) <= _MAX_FRAMES:
        raise ValueError("Invalid history length")
    for i, frame in enumerate(frames):
        if type(frame) is not dict or frame.keys() != _FRAME_KEYS:
            raise ValueError("Invalid history frame")
        state = frame["state"]
        if type(state) is not dict or not state.keys() <= set(fields):
            raise ValueError("Unapproved history state")
        for value in state.values():
            _scalar(value)
        _timestamp(frame["updated_at"])
        nodes, step, version = (
            frame["completed_nodes"],
            frame["step_count"],
            frame["version"],
        )
        if (
            type(nodes) is not list
            or type(step) is not int
            or type(version) is not int
            or not 0 <= step <= len(nodes) <= min(_MAX_NODES, 65 * step)
            or not 1 <= version < 2**63
            or frame["updated_at"] < provenance["created_at"]
            or frame["status"] not in ("running", "completed", "interrupted", "failed")
            or (frame["status"] == "completed") != (frame["next_node"] is None)
        ):
            raise ValueError("Inconsistent history frame")
        if any(_identifier(node) == END for node in nodes) or (
            frame["next_node"] is not None and _identifier(frame["next_node"]) == END
        ):
            raise ValueError("Reserved history node")
        if i:
            _transition(frames[i - 1], frame)


def sanitize(
    tenant: str, source: str, frames: list[_Record], fields: tuple[str, ...]
) -> bytes:
    """Project one trusted native history (or retained suffix) into v1 bytes.

    Supply only reviewed scalar field names. Invalid input raises ValueError.
    """
    _policy(tenant, fields)
    _identifier(source)
    if type(frames) is not list or not 1 <= len(frames) <= _MAX_FRAMES:
        raise ValueError("Invalid history length")
    projected: list[_Record] = []
    size = 0
    for item in frames:
        if (
            type(item) is not dict
            or item.keys() - {"initial_digest", "_child", "_route_source"}
            != _NATIVE_KEYS
        ):
            raise ValueError("Expected native workflow checkpoints")
        _timestamp(item["created_at"])
        try:
            WorkflowCheckpoint.from_dict(item)
        except (TypeError, OverflowError, RecursionError, ValueError) as exc:
            raise ValueError("Malformed native checkpoint") from exc
        if any(
            item[key] != frames[0][key]
            for key in ("created_at", "workflow_name", "run_id")
        ):
            raise ValueError("Mixed history provenance")
        frame = {key: item[key] for key in _FRAME_KEYS}
        frame["state"] = {
            k: _scalar(item["state"][k]) for k in fields if k in item["state"]
        }
        size += len(_encode(frame))
        if size > _MAX_BYTES:
            raise ValueError("History exceeds 1 MiB")
        projected.append(frame)
    first = frames[0]
    doc = {
        "format": _FORMAT,
        "tenant": tenant,
        "source": source,
        "workflow": first["workflow_name"],
        "provenance": {
            "run_sha256": hashlib.sha256(first["run_id"].encode()).hexdigest(),
            "created_at": first["created_at"],
        },
        "frames": projected,
    }
    _validate(doc, fields)
    raw = _encode({**doc, "checksum": hashlib.sha256(_encode(doc)).hexdigest()})
    if len(raw) > _MAX_BYTES:
        raise ValueError("History exceeds 1 MiB")
    return raw


def parse(tenant: str, raw: bytes, fields: tuple[str, ...]) -> _Record:
    """Return detached inspection evidence, or raise ValueError on invalid v1 bytes."""
    _policy(tenant, fields)
    if type(raw) is not bytes or not 1 <= len(raw) <= _MAX_BYTES:
        raise ValueError("Expected at most 1 MiB of history bytes")
    try:
        doc = json.loads(raw.decode("utf-8"))
    except (ValueError, RecursionError) as exc:
        raise ValueError("Malformed history JSON") from exc
    if (
        type(doc) is not dict
        or doc.keys()
        != {
            "format",
            "tenant",
            "source",
            "workflow",
            "provenance",
            "frames",
            "checksum",
        }
        or type(doc["checksum"]) is not str
        or doc["format"] != _FORMAT
        or doc["tenant"] != tenant
    ):
        raise ValueError("Invalid history format or tenant")
    _validate(doc, fields)
    # Canonical round-trip also rejects duplicate keys, including escaped aliases.
    if (
        raw != _encode(doc)
        or doc["checksum"]
        != hashlib.sha256(
            _encode({k: v for k, v in doc.items() if k != "checksum"})
        ).hexdigest()
    ):
        raise ValueError("History integrity check failed")
    return doc
