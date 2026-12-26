# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private host admission and client operations for guarded workflows."""

from __future__ import annotations

import hashlib
import json
import math
import re
from dataclasses import dataclass
from typing import Any, Iterable, Mapping, Optional

from ..autonomy.graph import GraphDefinition, _typed
from ..autonomy.guardrails import Guardrails, StagePolicy, WorkflowGuard, _Observer
from ..autonomy.workflow import NodeHandler
from .db import Database, DurableError, invalid_text


def _edges(nodes: dict[str, Any]) -> set[str]:
    """Match the compiler's edge.traverse targets, including both fork legs."""
    edges = set()
    for name, node in nodes.items():
        if "next" in node:
            edges.add(f"{name}:{node['next']}")
        elif "routes" in node:
            edges.update(f"{name}:{dest}" for dest in node["routes"].values())
        elif "fork" in node:
            for branch in node["fork"]:
                edges.add(f"{name}:{branch}")
                edges.add(f"{branch}:{node['join']}")
    return edges


def _admit(graph: GraphDefinition, policy: StagePolicy, effects: frozenset[str]) -> str:
    spec = json.loads(graph.to_json())
    nodes = spec["nodes"]
    boundary = WorkflowGuard(Guardrails(policy.tenant, policy))
    if (
        set(policy.stages) != boundary.stages
        or "run.retry" in policy.stages
        or any("subgraph" in node for node in nodes.values())
    ):
        raise DurableError("INVALID_PLAN")

    forks = {key for key, node in nodes.items() if "fork" in node}
    branches = {key for node in nodes.values() for key in node.get("fork", [])}
    sequential = set(nodes) - branches
    if not effects <= sequential - forks:
        raise DurableError("INVALID_PLAN")

    targets = {
        "edge.traverse": _edges(nodes),
        "fork.start": forks,
        "branch.start": branches,
        "join.commit": {nodes[key]["join"] for key in forks},
        "checkpoint.save": sequential,
        "run.recover": sequential,
        "run.resume": sequential,
    }
    for rule in policy.rules:
        if rule.effect == "require_approval" and (
            rule.stage != "node.enter" or rule.target not in sequential
        ):
            raise DurableError("INVALID_PLAN")
        if rule.target is not None and rule.target not in targets.get(
            rule.stage, nodes
        ):
            raise DurableError("INVALID_PLAN")

    # Compilation validates reachability and required stages without executing.
    graph.compile({name: lambda context: None for name in nodes}, boundary=boundary)
    return str(spec["name"])


@dataclass(frozen=True, init=False, repr=False)
class GuardedPlan:
    """Immutable host configuration. Invalid plans raise DurableError before I/O."""

    _snapshot: str
    policy: StagePolicy
    effects: frozenset[str]
    workspace: str
    cap: str
    fingerprint: str

    def __init__(
        self,
        graph: GraphDefinition,
        policy: StagePolicy,
        version: str,
        *,
        effects: Iterable[str] = (),
    ) -> None:
        if (
            type(graph) is not GraphDefinition
            or type(policy) is not StagePolicy
            or type(version) is not str
            or not re.fullmatch(r"[A-Za-z0-9_.-]{1,79}", version)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", policy.tenant)
            or isinstance(effects, (str, bytes))
        ):
            raise DurableError("INVALID_PLAN")
        try:
            snapshot = graph.to_json()
            names = frozenset(effects)
            name = _admit(GraphDefinition(snapshot), policy, names)
        except (TypeError, ValueError, RecursionError):
            raise DurableError("INVALID_PLAN") from None
        canonical = json.dumps(
            [snapshot, policy.to_json(), sorted(names)], separators=(",", ":")
        )
        object.__setattr__(self, "_snapshot", snapshot)
        object.__setattr__(self, "policy", policy)
        object.__setattr__(self, "effects", names)
        object.__setattr__(self, "workspace", policy.tenant)
        object.__setattr__(self, "cap", f"{name}@{version}")
        object.__setattr__(
            self, "fingerprint", hashlib.sha256(canonical.encode()).hexdigest()
        )

    @property
    def graph(self) -> GraphDefinition:
        """Return a detached graph so edits cannot affect the pinned version."""
        return GraphDefinition(self._snapshot)

    def define(self, db: Database) -> None:
        """Owner-only installation. An identical active pin is idempotent."""
        key = (self.workspace, self.cap, self.fingerprint)
        with db._transaction() as cur:
            cur.execute(
                "INSERT INTO maple_v1.guard_plans(workspace,cap,fingerprint) "
                "VALUES (%s,%s,%s) ON CONFLICT DO NOTHING",
                key,
            )
            cur.execute(
                "SELECT 1 FROM maple_v1.guard_plans WHERE workspace=%s "
                "AND cap=%s AND fingerprint=%s AND active FOR SHARE",
                key,
            )
            if not cur.fetchone():
                raise DurableError("VERSION_CONFLICT")

    def _call(self, db: Database, run_id: str, op: str, **fields: Any) -> Any:
        if type(run_id) is not str or not re.fullmatch(
            r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", run_id
        ):
            raise DurableError("INVALID_REQUEST")
        try:
            body = json.dumps(
                {**fields, "pin": self.fingerprint},
                allow_nan=False,
                ensure_ascii=False,
                separators=(",", ":"),
            )
        except (TypeError, ValueError, RecursionError):
            raise DurableError("INVALID_JSON") from None
        return db.call("guard_action", self.workspace, self.cap, run_id, op, body)

    def _inputs(self, state: Mapping[str, Any]) -> dict[str, Any]:
        spec = json.loads(self._snapshot)
        if not isinstance(state, Mapping):
            raise DurableError("INVALID_INPUT")
        values = dict(state)
        if (
            values.keys() != set(spec["inputs"])
            or not _typed(values, spec["state"])
            or any(
                isinstance(v, float) and not math.isfinite(v) for v in values.values()
            )
            or any(isinstance(v, str) and invalid_text(v) for v in values.values())
        ):
            raise DurableError("INVALID_INPUT")
        return values

    def submit(self, db: Database, run_id: str, state: Mapping[str, Any]) -> None:
        """Submit exact graph inputs. Identical submissions reuse the run."""
        self._call(db, run_id, "submit", inputs=self._inputs(state))

    def approve(
        self, db: Database, run_id: str, request_id: str, *, ttl: int = 300
    ) -> None:
        """Approve one pending visit for up to 3600 seconds."""
        self._call(db, run_id, "approve", request_id=request_id, ttl=ttl)

    def status(self, db: Database, run_id: str) -> dict[str, Any]:
        """Read protected run state and recent audit events."""
        return dict(self._call(db, run_id, "status"))

    def revoke(self, db: Database) -> None:
        """Permanently retire this version across all runs."""
        self._call(db, "plan", "revoke")

    def sweep(self, db: Database, run_id: str) -> None:
        """Move expired outstanding work to reconciliation."""
        self._call(db, run_id, "sweep")

    def resolve(self, db: Database, run_id: str, evidence: str) -> None:
        """Close uncertain work with an evidence reference, without replay."""
        self._call(db, run_id, "resolve", evidence=evidence)

    def step(
        self,
        db: Database,
        run_id: str,
        agent_id: str,
        token: str,
        handlers: Mapping[str, NodeHandler],
        *,
        ttl: int = 30,
        observe: Optional[_Observer] = None,
    ) -> str:
        """Lease and execute one step, returning the published status."""
        from ._guard_step import execute

        return execute(self, db, run_id, agent_id, token, handlers, ttl, observe)
