"""Disposable, process-local MAPLE workflow upgrade and recovery drill."""

import json
import re
from hashlib import sha256
from threading import Lock

from maple.autonomy import (
    InMemoryCheckpointStore,
    Workflow,
    WorkflowCheckpoint,
    WorkflowContext,
    WorkflowPause,
)

_CAPACITY = 64
_MAX_TICK = 2**31 - 1
_MAX_BACKUP = _CAPACITY * 2048


def _bounded(value: int, limit: int) -> None:
    if type(value) is not int or not 0 <= value <= limit:
        raise ValueError(f"expected integer in [0, {limit}]")


def _validate_id(run_id: str) -> None:
    if not isinstance(run_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", run_id):
        raise ValueError("invalid synthetic run ID")


def route(run_id: str, percent: int) -> str:
    """Assign a stable cohort across processes and increasing percentages."""
    _validate_id(run_id)
    _bounded(percent, 100)
    bucket = int.from_bytes(sha256(run_id.encode()).digest()[:4], "big") % 100
    return "v2" if bucket < percent else "v1"


def _workflow(version: str, store: InMemoryCheckpointStore) -> Workflow:
    if version not in ("v1", "v2"):
        raise ValueError("unsupported workflow version")

    def timer(context: WorkflowContext) -> dict[str, str]:
        if context.resume_value is None:
            raise WorkflowPause({"due": context.state["due"]})
        return {"executed": version}

    workflow = Workflow(version, checkpoint_store=store)
    workflow.add_node("timer", timer).unwrap()
    workflow.set_entry_point("timer").unwrap()
    workflow.add_edge("timer").unwrap()
    return workflow


class Rollout:
    """Serialize local operations, including the fixed in-memory timer handler.

    Backups cover checkpoints only. The live controller retains routing policy
    and trusts only its latest snapshot until the next checkpoint mutation.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self._percent = 0
        self._store = InMemoryCheckpointStore()
        self._ids: set[str] = set()
        self._digest: bytes | None = None

    def deploy(self, percent: int) -> None:
        _bounded(percent, 100)
        with self._lock:
            self._percent = percent

    def schedule(self, run_id: str, due: int) -> str:
        _bounded(due, _MAX_TICK)
        with self._lock:
            version = route(run_id, self._percent)
            if run_id in self._ids:
                raise ValueError("duplicate timer")
            if len(self._ids) >= _CAPACITY:
                raise ValueError("timer capacity reached")
            self._digest = None
            run = (
                _workflow(version, self._store)
                .run({"due": due}, run_id=run_id)
                .unwrap()
            )
            if run.status != "interrupted" or run.interrupt_payload != {"due": due}:
                raise RuntimeError("timer failed to pause")
            self._ids.add(run_id)
            return version

    def _load(self, run_id: str) -> WorkflowCheckpoint:
        checkpoint = self._store.load(run_id).unwrap()
        if checkpoint is None:
            raise ValueError("unknown timer")
        return checkpoint

    def claim(self, run_id: str, now: int) -> str | None:
        """Return the executing version only on the first due claim."""
        _validate_id(run_id)
        _bounded(now, _MAX_TICK)
        with self._lock:
            checkpoint = self._load(run_id)
            if checkpoint.status == "completed" or now < checkpoint.state["due"]:
                return None
            self._digest = None
            workflow = _workflow(checkpoint.workflow_name, self._store)
            run = workflow.resume(run_id, resume_value=now).unwrap()
            if (
                run.status != "completed"
                or run.state["executed"] != checkpoint.workflow_name
            ):
                raise RuntimeError("timer failed to complete on pinned version")
            return checkpoint.workflow_name

    def backup(self) -> bytes:
        with self._lock:
            rows = [self._load(key).to_dict() for key in sorted(self._ids)]
            data = json.dumps(rows, sort_keys=True).encode()
            if len(data) > _MAX_BACKUP:
                raise RuntimeError("checkpoint backup exceeds limit")
            self._digest = sha256(data).digest()
            return data

    def restore(self, data: bytes) -> int:
        """Verify before decoding and swap only after all checkpoints load."""
        with self._lock:
            if (
                type(data) is not bytes
                or len(data) > _MAX_BACKUP
                or sha256(data).digest() != self._digest
            ):
                raise ValueError("corrupt, foreign or stale backup")
            restored = InMemoryCheckpointStore()
            loaded: set[str] = set()
            for row in json.loads(data):
                checkpoint = WorkflowCheckpoint.from_dict(row)
                saved = restored.save(checkpoint).unwrap()
                loaded.add(saved.run_id)
            if loaded != self._ids:
                raise RuntimeError("incomplete checkpoint restore")
            self._store = restored
            return len(loaded)


def exercise() -> dict[str, int]:
    """Qualify two fixed versions against a synthetic logical clock."""
    rollout = Rollout()
    pins = {"old": rollout.schedule("old", 10)}
    rollout.deploy(25)
    for i in range(8):
        key = f"job-{i}"
        pins[key] = rollout.schedule(key, 10)
    canaries = list(pins.values()).count("v2")
    if pins["old"] != "v1" or canaries != 2:
        raise RuntimeError("unexpected canary assignment")
    rollout.deploy(100)
    pins["promoted"] = rollout.schedule("promoted", 10)
    restored = rollout.restore(rollout.backup())
    if restored != len(pins) or rollout.claim("old", 9) is not None:
        raise RuntimeError("timer recovery failed")
    rollout.deploy(0)
    pins["rollback"] = rollout.schedule("rollback", 10)
    if pins["promoted"] != "v2" or pins["rollback"] != "v1":
        raise RuntimeError("promotion or rollback failed")
    completed = 0
    for key, version in pins.items():
        if rollout.claim(key, 10) != version or rollout.claim(key, 11) is not None:
            raise RuntimeError("incorrect or duplicate execution")
        completed += 1
    return {
        "canary_runs": canaries,
        "restored_runs": restored,
        "completed_runs": completed,
    }
