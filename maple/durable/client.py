# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Receipts and operator decisions for versioned workflows."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from .db import Database, DurableError, invalid_text


def encode(value: Any) -> str:
    """Bounded JSON without coercion of keys or non-finite numbers."""
    try:
        encoded = json.dumps(value, allow_nan=False, ensure_ascii=False, sort_keys=True)
        if (
            len(encoded.encode()) > 65536
            or json.loads(encoded) != value
            or "\\u0000" in encoded.replace("\\\\", "")
        ):
            raise ValueError
        return encoded
    except (UnicodeError, ValueError, TypeError, RecursionError):
        raise DurableError("INVALID_JSON") from None


def definition(workflow: str, version: str, steps: Any) -> str:
    """Only the deployment owner may install a new immutable definition."""
    if not all(
        isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,79}", x)
        for x in (workflow, version)
    ):
        raise DurableError("INVALID_WORKFLOW")
    if not isinstance(steps, list) or not 1 <= len(steps) <= 64:
        raise DurableError("INVALID_PLAN")
    for group in steps:
        if not isinstance(group, list) or not 1 <= len(group) <= 16:
            raise DurableError("INVALID_PLAN")
        names = set()
        for step in group:
            if (
                not isinstance(step, dict)
                or set(step) - {"name", "policy", "approval", "delay_seconds"}
                or not isinstance(step.get("name"), str)
                or not re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", step["name"])
                or step["name"] in names
                or step.get("policy") not in ("pure", "keyed", "opaque")
                or not isinstance(step.get("approval", False), bool)
                or type(step.get("delay_seconds", 0)) is not int
                or not 0 <= step.get("delay_seconds", 0) <= 604800
                or (
                    len(group) > 1
                    and (step.get("approval") or step["policy"] != "pure")
                )
            ):
                raise DurableError("INVALID_PLAN")
            names.add(step["name"])
    return encode(steps)


@dataclass(frozen=True)
class DurableClient:
    """All commands are scoped to the authenticated login and workspace."""

    db: Database
    workspace: str

    def get_statistics(self) -> dict[str, int | float]:
        """Read workspace gauges or raise FORBIDDEN without an operator grant.

        Register this callable with MetricsRegistry.register("durable",
        client.get_statistics). Ages are seconds, zero when no task qualifies.
        Retry exhaustion counts failed runs and unresolved final keyed attempts.
        """
        return dict(self.db.call("runtime_stats", self.workspace))

    def submit(
        self,
        key: str,
        workflow: str,
        version: str,
        payload: Any,
        steps: list[list[dict[str, Any]]],
    ) -> Any:
        """Return the same receipt on identical resubmission, or raise on conflict."""
        if (
            not isinstance(key, str)
            or not key.strip()
            or len(key) > 200
            or invalid_text(key)
        ):
            raise DurableError("INVALID_KEY")
        return self.db.call(
            "submit_run",
            self.workspace,
            key,
            workflow,
            version,
            encode(payload),
            definition(workflow, version, steps),
        )

    def status(self, run_id: str) -> Any:
        """Read a checkpoint and the active group without changing ownership."""
        return self.db.call("read_run", self.workspace, run_id, "status")

    def history(self, run_id: str) -> Any:
        """Return redacted transition events in revision order."""
        return self.db.call("read_run", self.workspace, run_id, "history")

    def result(self, run_id: str) -> Any:
        """Fetch the last group's outputs after success, else RESULT_NOT_READY."""
        return self.db.call("read_run", self.workspace, run_id, "result")

    def _decision(
        self, run_id: str, revision: int, action: str, reason: str, output: Any = None
    ) -> Any:
        if (
            not isinstance(reason, str)
            or not reason.strip()
            or len(reason) > 512
            or invalid_text(reason)
        ):
            raise DurableError("INVALID_REASON")
        return self.db.call(
            "decide_run",
            self.workspace,
            run_id,
            revision,
            action,
            reason,
            encode(output),
        )

    def cancel(self, run_id: str, revision: int, reason: str) -> Any:
        """Stop dispatch. Already issued external work may require reconciliation."""
        return self._decision(run_id, revision, "cancel", reason)

    def approve(self, run_id: str, revision: int, reason: str) -> Any:
        """Allow one pending action. The submitter cannot approve their own run."""
        return self._decision(run_id, revision, "approve", reason)

    def revoke(self, run_id: str, revision: int, reason: str) -> Any:
        """Withdraw approval before the guarded dispatch transition."""
        return self._decision(run_id, revision, "revoke", reason)

    def resolve(self, run_id: str, revision: int, reason: str, output: Any) -> Any:
        """Record verified external success without dispatching the action again."""
        return self._decision(run_id, revision, "resolve", reason, output)
