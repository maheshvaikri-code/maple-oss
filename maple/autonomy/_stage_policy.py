# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private, side-effect-free evaluator for host-selected runtime boundaries."""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from time import monotonic
from typing import Any, Dict, List, Optional, Tuple

_STAGES = frozenset(
    "run.start run.end model.before model.after tool.before tool.after "
    "handoff.before handoff.after memory.read memory.write node.enter node.exit "
    "state.commit edge.traverse fork.start branch.start join.commit checkpoint.save "
    "run.resume run.retry run.recover".split()
)
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}")
_MAX_BYTES = 65536


def _name(value: Any) -> bool:
    return type(value) is str and _NAME.fullmatch(value) is not None


def _scalar(value: Any) -> bool:
    if type(value) is int:
        return -(2**53 - 1) <= value <= 2**53 - 1
    return type(value) is bool or _name(value)


def _unique(pairs: List[Tuple[str, Any]]) -> Dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError
    return result


@dataclass(frozen=True, repr=False)
class _Rule:
    id: str
    stage: str
    target: Optional[str]
    effect: str
    key: Optional[str]
    op: str
    value: Any
    value_type: type  # Keep bool and integer operands distinct in equality and hashes.

    @classmethod
    def parse(cls, raw: Any, stages: Tuple[str, ...]) -> _Rule:
        if (
            type(raw) is not dict
            or raw.keys() - {"id", "stage", "target", "when", "effect"}
            or not _name(raw["id"])
            or raw["stage"] not in stages
            or raw["effect"] not in ("deny", "require_approval")
            or ("target" in raw and not _name(raw["target"]))
        ):
            raise ValueError
        key, op, value = None, "", None
        if "when" in raw:
            when = raw["when"]
            if type(when) is not dict or when.keys() != {"key", "op", "value"}:
                raise ValueError
            key, op, value = when["key"], when["op"], when["value"]
            if (
                not _name(key)
                or op not in ("eq", "gt", "gte")
                or not _scalar(value)
                or (op != "eq" and type(value) is not int)
            ):
                raise ValueError
        return cls(
            raw["id"],
            raw["stage"],
            raw.get("target"),
            raw["effect"],
            key,
            op,
            value,
            type(value),
        )

    def matches(self, facts: Dict[str, Any]) -> bool:
        if self.key is None:
            return True
        actual = facts.get(self.key)
        if type(actual) is not self.value_type:
            raise ValueError
        if self.op == "eq":
            return bool(actual == self.value)
        if type(actual) is not int or type(self.value) is not int:
            raise ValueError
        if self.op == "gt":
            return bool(actual > self.value)
        return bool(actual >= self.value)


@dataclass(frozen=True)
class Decision:
    revision: str
    effect: str
    reason: str
    rules: Tuple[str, ...] = ()

    def __bool__(self) -> bool:
        raise TypeError("check decision.effect explicitly")


@dataclass(frozen=True, repr=False)
class StagePolicy:
    """The host supplies current revision and facts."""

    tenant: str
    revision: str
    stages: Tuple[str, ...]
    rules: Tuple[_Rule, ...]

    def __init__(self, text: str) -> None:
        """Decode a bounded v1 policy. Never surface source text in failures."""
        try:
            if (
                type(text) is not str
                or len(text) > _MAX_BYTES
                or len(text.encode()) > _MAX_BYTES
            ):
                raise ValueError
            # Schema strings cannot contain brackets or braces. Reject them
            # inside strings too, before handing nested input to the decoder.
            depth = 0
            quoted = False
            escaped = False
            for char in text:
                if escaped:
                    escaped = False
                    continue
                if quoted and char == "\\":
                    escaped = True
                    continue
                if char == '"':
                    quoted = not quoted
                elif char in "[]{}":
                    depth += 1 if char in "[{" else -1
                    if quoted or not 0 <= depth <= 4:
                        raise ValueError
            raw = json.loads(text, object_pairs_hook=_unique)
            if (
                type(raw) is not dict
                or raw.keys() != {"schema", "tenant", "revision", "stages", "rules"}
                or type(raw["schema"]) is not int
                or raw["schema"] != 1
                or not _name(raw["tenant"])
                or not _name(raw["revision"])
                or type(raw["stages"]) is not list
                or not 1 <= len(raw["stages"]) <= len(_STAGES)
                or type(raw["rules"]) is not list
                or not 1 <= len(raw["rules"]) <= 128
            ):
                raise ValueError
            stages = tuple(raw["stages"])
            if len(set(stages)) != len(stages) or not set(stages) <= _STAGES:
                raise ValueError
            rules = tuple(_Rule.parse(row, stages) for row in raw["rules"])
            if len({rule.id for rule in rules}) != len(rules):
                raise ValueError
            if set(stages) != {rule.stage for rule in rules}:
                raise ValueError
            object.__setattr__(self, "tenant", raw["tenant"])
            object.__setattr__(self, "revision", raw["revision"])
            object.__setattr__(self, "stages", stages)
            object.__setattr__(self, "rules", rules)
            return
        except (TypeError, ValueError, KeyError, RecursionError):
            pass
        raise ValueError("invalid stage policy")

    def to_json(self) -> str:
        """Host-only configuration export. Never include it in telemetry."""
        rows = []
        for rule in self.rules:
            row: Dict[str, Any] = dict(id=rule.id, stage=rule.stage, effect=rule.effect)
            if rule.target is not None:
                row["target"] = rule.target
            if rule.key is not None:
                row["when"] = dict(key=rule.key, op=rule.op, value=rule.value)
            rows.append(row)
        return json.dumps(
            dict(
                schema=1,
                tenant=self.tenant,
                revision=self.revision,
                stages=self.stages,
                rules=rows,
            ),
            separators=(",", ":"),
        )

    def evaluate(
        self,
        *,
        tenant: str,
        revision: str,
        stage: str,
        target: str,
        facts: Dict[str, Any],
        deadline: float,
    ) -> Decision:
        """Use an absolute monotonic deadline. No effect or approval is executed."""
        try:
            start = monotonic()
            if (
                type(deadline) not in (float, int)
                or not math.isfinite(deadline)
                or not math.isfinite(start)
                or start >= deadline
            ):
                return Decision(self.revision, "deny", "deadline")
            if (
                not _name(tenant)
                or tenant != self.tenant
                or not _name(revision)
                or revision != self.revision
                or not _name(stage)
                or stage not in self.stages
                or not _name(target)
            ):
                return Decision(self.revision, "deny", "scope")
            if type(facts) is not dict or len(facts) > 128:
                raise ValueError
            snapshot = facts.copy()
            if len(snapshot) > 128 or any(
                not _name(k) or not _scalar(v) for k, v in snapshot.items()
            ):
                raise ValueError
            approvals = []
            for rule in self.rules:
                if rule.stage != stage or rule.target not in (None, target):
                    continue
                if rule.matches(snapshot):
                    if rule.effect == "deny":
                        return Decision(self.revision, "deny", "blocked", (rule.id,))
                    approvals.append(rule.id)
            if not start <= monotonic() < deadline:
                return Decision(self.revision, "deny", "deadline")
            if approvals:
                return Decision(
                    self.revision, "require_approval", "review", tuple(approvals)
                )
            return Decision(self.revision, "allow", "clear")
        except (ValueError, TypeError, OverflowError, OSError, RuntimeError):
            return Decision(self.revision, "deny", "invalid_context")
