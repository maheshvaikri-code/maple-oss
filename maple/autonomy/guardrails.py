# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Host-selected local policy bindings and single-process workflow review."""

from __future__ import annotations

import hashlib
import json
import secrets
from dataclasses import dataclass
from sys import float_info
from threading import Lock
from time import monotonic
from typing import Any, Callable, Dict, FrozenSet, Mapping, Optional, Tuple

from ._stage_policy import _STAGES, Decision, StagePolicy, _name
from .workflow import WorkflowContext, WorkflowPause

__all__ = ["Decision", "Guardrails", "StagePolicy", "WorkflowGuard"]

_WORKFLOW = frozenset(
    "node.enter node.exit state.commit edge.traverse fork.start branch.start "
    "join.commit checkpoint.save run.resume run.retry run.recover".split()
)
_MAX_REQUESTS = 1024
_Observer = Callable[[str, str, str], object]
_Project = Callable[[str, str, Any], Mapping[str, Any]]


def _duration(seconds: float) -> float:
    if type(seconds) not in (float, int) or not 0 < seconds <= float_info.max:
        raise ValueError("expected finite positive seconds")
    return float(seconds)


@dataclass(frozen=True, init=False, repr=False)
class Guardrails:
    """Bind a tenant snapshot to trusted synchronous host callbacks.

    A missing revision reader pins the supplied snapshot. The deadline checks
    elapsed time, so callbacks must bound their own work and be thread-safe.
    A facts callback replaces the default top-level mapping projection.
    """

    tenant: str
    policy: StagePolicy
    current_revision: Optional[Callable[[], str]]
    facts: Optional[_Project]
    timeout: float
    observe: Optional[_Observer]

    def __init__(
        self,
        tenant: str,
        policy: StagePolicy,
        *,
        current_revision: Optional[Callable[[], str]] = None,
        facts: Optional[_Project] = None,
        timeout: float = 1.0,
        observe: Optional[_Observer] = None,
    ) -> None:
        if (
            type(policy) is not StagePolicy
            or not _name(tenant)
            or tenant != policy.tenant
            or (current_revision is not None and not callable(current_revision))
            or (facts is not None and not callable(facts))
            or (observe is not None and not callable(observe))
        ):
            raise ValueError("invalid guardrail binding")
        object.__setattr__(self, "tenant", tenant)
        object.__setattr__(self, "policy", policy)
        object.__setattr__(self, "current_revision", current_revision)
        object.__setattr__(self, "facts", facts)
        object.__setattr__(self, "observe", observe)
        object.__setattr__(self, "timeout", _duration(timeout))

    def _current(self) -> bool:
        if self.current_revision is None:
            return True
        revision = self.current_revision()
        return _name(revision) and revision == self.policy.revision

    def check(self, stage: str, target: str, value: Any) -> Decision:
        """Only an explicit allow permits dispatch. Unknown stages fail closed."""
        return self._check(stage, target, value, {})

    def _check(
        self, stage: str, target: str, value: Any, trusted: Dict[str, int]
    ) -> Decision:
        if self.observe is None:
            return self._evaluate(stage, target, value, trusted)
        start = monotonic()
        result = self._evaluate(stage, target, value, trusted)
        if type(stage) is not str or stage not in _STAGES or result.reason == "unbound":
            return result
        try:
            self.observe(stage, result.effect, result.reason)
        except Exception:
            # A best-effort sink has no authority and may raise sensitive errors.
            pass
        if result.effect == "deny":
            return result
        try:
            if self._current() and start <= monotonic() < start + self.timeout:
                return result
        except Exception:
            pass
        return Decision(self.policy.revision, "deny", "invalid_context")

    def _evaluate(
        self, stage: str, target: str, value: Any, trusted: Dict[str, int]
    ) -> Decision:
        policy = self.policy
        denied = Decision(policy.revision, "deny", "invalid_context")
        try:
            start = monotonic()
            deadline = start + self.timeout
            if not _name(stage) or stage not in _STAGES or not self._current():
                return denied
            if stage not in policy.stages:
                result = Decision(policy.revision, "allow", "unbound")
            else:
                if not _name(target) or not start <= monotonic() < deadline:
                    return denied
                if self.facts is None:
                    source = value if isinstance(value, Mapping) else {}
                else:
                    source = self.facts(stage, target, value)
                    if not isinstance(source, Mapping):
                        return denied
                keys = {
                    rule.key
                    for rule in policy.rules
                    if rule.stage == stage
                    and rule.target in (None, target)
                    and rule.key is not None
                }
                facts = {
                    key: trusted[key] if key in trusted else source[key]
                    for key in keys
                    if key in trusted or key in source
                }
                result = policy.evaluate(
                    tenant=self.tenant,
                    revision=policy.revision,
                    stage=stage,
                    target=target,
                    facts=facts,
                    deadline=deadline,
                )
            if self._current() and start <= monotonic() < deadline:
                return result
        except Exception:
            # Host exceptions can contain raw inputs, including provider secrets.
            return denied
        return denied


@dataclass(repr=False)
class _Review:
    request_id: str
    digest: bytes
    expires: float
    reviewer: Optional[str] = None


class WorkflowGuard:
    """Thread-safe local review ledger. Only a trusted host may call approve.

    One outstanding review per workflow, run and node. An amended visit replaces
    it. Restarting loses approvals. The host must authenticate the reviewer and
    authorize the review independently of the public pause payload.
    """

    def __init__(self, guardrails: Guardrails, *, ttl: float = 300) -> None:
        if type(guardrails) is not Guardrails:
            raise ValueError("expected a Guardrails binding")
        self._guardrails = guardrails
        self._ttl = _duration(ttl)
        self._lock = Lock()
        self._requests: Dict[Tuple[str, str, str], _Review] = {}

    @property
    def stages(self) -> FrozenSet[str]:
        """Declared policy stages enforced at workflow boundaries."""
        return _WORKFLOW.intersection(self._guardrails.policy.stages)

    def approve(self, request_id: str, *, reviewer: str) -> bool:
        """Grant at most once before expiration. Never accepts workflow input."""
        if type(request_id) is not str or not _name(reviewer):
            return False
        with self._lock:
            for review in self._requests.values():
                if review.request_id == request_id:
                    if review.reviewer is not None or monotonic() >= review.expires:
                        return False
                    review.reviewer = reviewer
                    return True
        return False

    def __call__(self, stage: str, target: str, context: WorkflowContext) -> None:
        """Recheck current policy before considering any single-use grant."""
        if stage not in _WORKFLOW or (
            stage == "node.enter" and target != context.node_name
        ):
            raise PermissionError("invalid workflow boundary")
        trusted = {
            "step_count": context.step_count,
            "retry_count": context.retry_count,
            "visit_count": context.visit_count,
        }
        binding = self._guardrails
        key = (context.workflow_name, context.run_id, context.node_name)
        scope = (
            key,
            trusted,
            context.state,
            context.resume_value,
            binding.tenant,
            binding.policy.revision,
        )
        # A trusted projector may normalize its input. Bind the original bytes.
        encoded = (
            json.dumps(
                scope, sort_keys=True, allow_nan=False, ensure_ascii=False
            ).encode()
            if stage == "node.enter" and stage in self.stages
            else b""
        )
        result = binding._check(stage, target, context.state, trusted)
        if result.effect == "allow" and stage != "node.enter":
            return
        with self._lock:
            if result.effect == "deny":
                for slot in list(self._requests):
                    if slot[:2] == key[:2]:
                        del self._requests[slot]
                raise PermissionError("workflow policy denied")
            previous = self._requests.pop(key, None)
            if result.effect == "allow":
                return
            if stage != "node.enter" or result.effect != "require_approval":
                raise PermissionError("unsupported workflow review")
            digest = hashlib.sha256(
                encoded + json.dumps(result.rules).encode()
            ).digest()
            now = monotonic()
            if previous and previous.expires > now and previous.digest == digest:
                if previous.reviewer is not None:
                    return
                review = previous
            else:
                if len(self._requests) >= _MAX_REQUESTS:
                    self._requests = {
                        slot: item
                        for slot, item in self._requests.items()
                        if item.expires > now
                    }
                    if len(self._requests) >= _MAX_REQUESTS:
                        raise PermissionError("review capacity exhausted")
                review = _Review(secrets.token_urlsafe(24), digest, now + self._ttl)
            self._requests[key] = review
            raise WorkflowPause({"request_id": review.request_id})
