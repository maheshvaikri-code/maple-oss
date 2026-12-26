# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Execute one compiled workflow transition per PostgreSQL lease."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from threading import Lock
from typing import TYPE_CHECKING, Any, Mapping, Optional

from ..autonomy.guardrails import Guardrails, _Observer
from ..autonomy.workflow import (
    Error,
    NodeHandler,
    NodeOutput,
    WorkflowCheckpoint,
    WorkflowContext,
    WorkflowPause,
)
from ..core.result import Result
from .db import Database, DurableError

if TYPE_CHECKING:
    from ._guarded import GuardedPlan


class _Transition(Exception):
    """Yield control before Workflow starts another sequential node."""


class _Store:
    """Private to the coordinator thread. Intermediate saves never reach SQL."""

    def __init__(self, checkpoint: Optional[WorkflowCheckpoint]) -> None:
        self.current = checkpoint

    def load(self, run_id: str) -> Result[Optional[WorkflowCheckpoint], Error]:
        return Result.ok(
            self.current if self.current and self.current.run_id == run_id else None
        )

    def save(
        self, checkpoint: WorkflowCheckpoint, expected_version: Optional[int] = None
    ) -> Result[WorkflowCheckpoint, Error]:
        previous = self.current
        if expected_version != (previous.version if previous else None):
            raise ValueError("invalid checkpoint version")
        self.current = replace(checkpoint, version=(expected_version or 0) + 1)
        if previous and checkpoint.step_count > previous.step_count:
            raise _Transition
        return Result.ok(self.current)


class _Lease:
    def __init__(
        self,
        plan: GuardedPlan,
        db: Database,
        run_id: str,
        agent: str,
        token: str,
        observe: Optional[_Observer],
    ) -> None:
        self.plan = plan
        self.db = db
        self.run_id = run_id
        self.identity: dict[str, Any] = dict(agent=agent, token=token)
        self.guard = Guardrails(plan.workspace, plan.policy, observe=observe)
        self.stages = plan.policy.stages
        # Only sequential nodes can require approval, by admission.
        self.binding: Optional[str] = None
        self._lock = Lock()
        self._failure: Optional[str] = None

    def call(self, op: str, **fields: Any) -> Any:
        # Workflow turns callback exceptions into ordinary failed runs. Latch
        # authority loss across fork threads so even a failure cannot publish.
        with self._lock:
            if self._failure:
                raise DurableError(self._failure)
        try:
            result = self.plan._call(
                self.db, self.run_id, op, **self.identity, **fields
            )
            if op == "check" and result is not True:
                raise DurableError("INVALID_AUTHORITY_RESPONSE")
            if op == "dispatch" and type(result) is not bool:
                raise DurableError("INVALID_AUTHORITY_RESPONSE")
            return result
        except Exception as exc:
            code = (
                exc.code if isinstance(exc, DurableError) else "AUTHORITY_UNAVAILABLE"
            )
            with self._lock:
                self._failure = code
            raise DurableError(code) from None

    def __call__(self, stage: str, target: str, context: WorkflowContext) -> None:
        self.call("check")
        trusted = dict(
            step_count=context.step_count,
            visit_count=context.visit_count,
            retry_count=context.retry_count,
        )
        decision = self.guard._check(stage, target, context.state, trusted)
        if decision.effect == "allow":
            return
        if decision.effect != "require_approval" or stage != "node.enter":
            raise PermissionError("policy denied")
        scope = (
            self.plan.fingerprint,
            self.run_id,
            target,
            trusted,
            context.state,
            decision.rules,
        )
        encoded = json.dumps(
            scope, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        self.binding = hashlib.sha256(encoded.encode()).hexdigest()

    def wrap(self, handler: NodeHandler) -> NodeHandler:
        if not callable(handler):
            raise ValueError("invalid handler")

        def invoke(context: WorkflowContext) -> NodeOutput:
            intent = (
                context.execution_key
                if context.node_name in self.plan.effects
                else None
            )
            if not self.call("dispatch", binding=self.binding, intent=intent):
                if self.binding is None:
                    raise PermissionError("dispatch denied")
                raise WorkflowPause(None)
            if self.binding is not None:
                # A reviewed source may fan out after consuming its own grant.
                self.binding = None
            try:
                return handler(context)
            except Exception:
                # Never delegate pause creation or error text to host handlers.
                raise RuntimeError("handler failed") from None

        return invoke


def execute(
    plan: GuardedPlan,
    db: Database,
    run_id: str,
    agent_id: str,
    token: str,
    handlers: Mapping[str, NodeHandler],
    ttl: int,
    observe: Optional[_Observer] = None,
) -> str:
    """Claim, evaluate and publish one transition with the same fenced identity."""
    lease = _Lease(plan, db, run_id, agent_id, token, observe)
    store = _Store(None)
    try:
        workflow = plan.graph.compile(
            {name: lease.wrap(fn) for name, fn in handlers.items()},
            boundary=lease,
            checkpoint_store=store,
        )
    except Exception:
        raise DurableError("INVALID_HANDLERS") from None
    claim = lease.call("claim", ttl=ttl)
    if not isinstance(claim, dict):
        raise DurableError("INVALID_AUTHORITY_RESPONSE")
    if claim.get("state") == "needs_reconciliation":
        return "needs_reconciliation"
    if (
        claim.get("state") != "leased"
        or type(claim.get("generation")) is not int
        or "checkpoint" not in claim
        or not isinstance(claim.get("inputs"), dict)
    ):
        raise DurableError("INVALID_AUTHORITY_RESPONSE")
    lease.identity["generation"] = claim["generation"]
    try:
        if claim["checkpoint"] is None:
            result = workflow.run(claim["inputs"], run_id=run_id)
        else:
            store.current = WorkflowCheckpoint.from_dict(claim["checkpoint"])
            if store.current.status == "interrupted":
                result = workflow.resume(run_id)
            else:
                result = workflow.recover(run_id)
        if result.is_err():
            # checkpoint.save itself may be denied. Never persist rejected state.
            store.current = None
    except _Transition:
        pass
    except Exception:
        store.current = None
    checkpoint = store.current or WorkflowCheckpoint(
        run_id, workflow.name, {}, [], None, "failed"
    )
    if checkpoint.status == "failed":
        checkpoint = replace(checkpoint, error={"errorType": "GUARDED_STEP_FAILED"})
    state = {"running": "ready", "interrupted": "awaiting_approval"}.get(
        checkpoint.status, checkpoint.status
    )
    return str(
        lease.call(
            "publish",
            state=state,
            checkpoint=checkpoint.to_dict(),
            binding=lease.binding if state == "awaiting_approval" else None,
        )
    )
