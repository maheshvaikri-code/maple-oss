"""One guarded, synthetic Studio boundary per command. Storage owns admission."""

from __future__ import annotations

from typing import Any, Callable

from maple.autonomy.graph import _typed
from maple.autonomy.guardrails import Guardrails, WorkflowGuard
from maple.autonomy.workflow import (
    END,
    Error,
    InMemoryCheckpointStore,
    WorkflowCheckpoint,
    WorkflowContext,
    WorkflowPause,
)
from maple.core.result import Result
from maple.designer.studio import DesignerError, _validate
from maple.durable._guarded import GuardedPlan
from maple.harness.guardrails import _fixtures, _Replay
from tools import _studio_fleet_runtime as runtime

_Row = dict[str, Any]
_Resolve = Callable[[int], _Row]
_Agent = Callable[[str, int], _Row]


def _check_rows(
    spec: _Row, inputs: _Row | None, outputs: _Row, bound: set[str]
) -> None:
    _fixtures({} if inputs is None else inputs, outputs, set(spec["nodes"]) - bound)
    if inputs is not None and (
        inputs.keys() != set(spec["inputs"]) or not _typed(inputs, spec["state"])
    ):
        raise DesignerError("Match the graph inputs and their declared types.")
    for name, node in spec["nodes"].items():
        if name in bound:
            continue
        row = outputs.get(name, {})
        if row.keys() != set(node.get("writes", [])) or not _typed(row, spec["state"]):
            raise DesignerError("Supply exactly the typed writes of each fixture task.")


def _require_fields(spec: _Row, target: str, keys: list[str]) -> None:
    """Follow paths where a required field is still missing, including cycles."""
    nodes = spec["nodes"]
    seen: dict[str, set[str]] = {}
    pending = [(spec["entry"], set(keys).difference(spec["inputs"]))]
    while pending:
        name, missing = pending.pop()
        unseen = missing - seen.setdefault(name, set())
        if not unseen:
            continue
        if name == target:
            raise DesignerError(
                "Supply projected fields on every path to the task or exit."
            )
        if name == END:
            continue
        seen[name].update(unseen)
        node = nodes[name]
        unseen.difference_update(node.get("writes", []))
        if "fork" in node:
            # All branches must commit together before the join can run.
            for branch in node["fork"]:
                unseen.difference_update(nodes[branch].get("writes", []))
            pending.append((node["join"], unseen))
        elif "next" in node:
            pending.append((node["next"], unseen))
        else:
            pending.extend((dest, unseen) for dest in set(node["routes"].values()))


def _prepare(
    document: _Row, config: _Row, resolve: _Resolve, agent: _Agent
) -> tuple[GuardedPlan, _Row]:
    plan = _validate(document)
    spec = document["graph"]
    nodes = spec["nodes"]
    if type(config) is not dict or config.keys() != {"inputs", "outputs", "bindings"}:
        raise DesignerError("Supply inputs, outputs and bindings.")
    bindings = config["bindings"]
    if (
        type(config["inputs"]) is not dict
        or type(bindings) is not dict
        or not bindings.keys() <= nodes.keys()
    ):
        raise DesignerError("Bind existing tasks only.")
    _check_rows(spec, config["inputs"], config["outputs"], set(bindings))
    targets: _Row = {}
    for name, binding in bindings.items():
        node = nodes[name]
        if name in document["effects"] or "next" not in node:
            raise DesignerError("Bind only sequential tasks without effects.")
        if (
            type(binding) is not dict
            or type(binding.get("version")) is not int
            or not 1 <= binding["version"] <= 2**53 - 1
        ):
            raise DesignerError("Pin a valid binding version.")
        version = binding["version"]
        writes = node.get("writes", [])
        if binding.get("kind") == "agent" and binding.keys() == {
            "kind",
            "id",
            "version",
            "topic",
        }:
            if len(writes) > 1 or (writes and spec["state"][writes[0]] != "string"):
                raise DesignerError("An agent can write one string or no fields.")
            runtime._text(binding["topic"], 128)
            runtime._text(binding["id"], 64)
            targets[name] = agent(binding["id"], version)
            runtime.validate(targets[name])
        elif binding.get("kind") == "graph" and binding.keys() == {
            "kind",
            "version",
            "outputs",
        }:
            child = resolve(version)
            targets[name] = _validate(child)
            sub = child["graph"]
            for key in set(sub["inputs"]).union(writes):
                if key not in spec["state"] or spec["state"][key] != sub["state"].get(
                    key
                ):
                    raise DesignerError(
                        "Match child input and return field names and types."
                    )
            _require_fields(spec, name, sub["inputs"])
            _require_fields(sub, END, writes)
            _check_rows(sub, None, binding["outputs"], set())
        else:
            raise DesignerError("Supply a complete graph or offline agent binding.")
    return plan, targets


class _Review(WorkflowGuard):
    """Reissue only the pending node's synthetic review in this fresh ledger."""

    def __init__(self, plan: GuardedPlan, pending: str | None) -> None:
        super().__init__(Guardrails(plan.policy.tenant, plan.policy))
        self.pending = pending

    def __call__(self, stage: str, target: str, context: WorkflowContext) -> None:
        try:
            super().__call__(stage, target, context)
        except WorkflowPause as pause:
            if stage != "node.enter" or target != self.pending:
                raise
            self.pending = None
            if not self.approve(pause.payload["request_id"], reviewer="simulation"):
                raise
            super().__call__(stage, target, context)


class _Saved(Exception):
    """Yield from Workflow after its first advancing save."""


class _Boundary(_Replay):
    def __init__(self, plan: GuardedPlan, prior: _Row | None, approve: bool) -> None:
        super().__init__(
            _Review(plan, prior["next_node"] if prior and approve else None)
        )
        self.denials: set[str] = set()
        self.previous = -1
        if prior:
            restored = WorkflowCheckpoint.from_dict(prior)
            InMemoryCheckpointStore.save(self, restored).unwrap()
            self.previous = restored.step_count

    def __call__(self, stage: str, target: str, context: WorkflowContext) -> None:
        try:
            super().__call__(stage, target, context)
        except PermissionError:
            with self.metrics_lock:
                self.denials.add(f"{target} · {stage} · denied")
            raise

    def save(
        self, checkpoint: WorkflowCheckpoint, expected_version: int | None = None
    ) -> Result[WorkflowCheckpoint, Error]:
        result = super().save(checkpoint, expected_version)
        # A resume first saves the same step with the interrupted flag cleared.
        if (
            result.is_ok()
            and checkpoint.status == "running"
            and checkpoint.step_count > self.previous
        ):
            raise _Saved
        return result


def _run(
    plan: GuardedPlan,
    inputs: _Row,
    prior: _Row | None,
    approve: bool,
    handler: Callable[[WorkflowContext], _Row],
) -> tuple[_Row, _Row]:
    store = _Boundary(plan, prior, approve)
    graph = plan.graph
    nodes = graph._spec["nodes"]
    flow = graph.compile(
        dict.fromkeys(nodes, handler), boundary=store, checkpoint_store=store
    )
    task = prior["next_node"] if prior else graph._spec["entry"]
    try:
        if prior is None:
            result = flow.run(inputs, run_id="studio")
        elif prior["status"] == "interrupted":
            result = flow.resume("studio")
        else:
            result = flow.recover("studio")
    except _Saved:
        pass
    else:
        if result.is_err():
            # A denied checkpoint.save or run.recover never commits proposed writes.
            failed = dict(
                prior or {"state": {}, "step_count": 0}, status="failed", next_node=None
            )
            return failed, _event(failed, [], [], store, task)
    saved = store.load("studio").unwrap()
    if saved is None:
        raise DesignerError("The workflow did not save a checkpoint.")
    snapshot = saved.to_dict()
    snapshot.update(interrupt_payload=None, error=None)
    before = len(prior["completed_nodes"]) if prior else 0
    completed = saved.completed_nodes[before:]
    writes = sorted(key for node in completed for key in nodes[node].get("writes", []))
    return snapshot, _event(snapshot, completed, writes, store, task)


def _event(
    snapshot: _Row, nodes: list[str], writes: list[str], store: _Boundary, task: str
) -> _Row:
    # Never include raw SDK exceptions, workflow errors or approval tokens.
    calls = sorted(store.denials)
    if snapshot["status"] == "failed" and not calls:
        calls.append(f"{task} · workflow · failed")
    return dict(
        status=snapshot["status"],
        next=snapshot["next_node"],
        step=snapshot.get("step_count", 0),
        nodes=nodes,
        writes=writes,
        edges=sorted(store.covered) if nodes else [],
        calls=calls,
    )


def step(
    document: _Row,
    config: _Row,
    checkpoint: _Row | None,
    approve: bool,
    resolve: _Resolve,
    agent: _Agent,
) -> tuple[_Row, _Row]:
    """Advance server snapshots. Resolvers enforce project scope and pins."""
    try:
        plan, targets = _prepare(document, config, resolve, agent)
    except DesignerError:
        raise
    except (ValueError, KeyError) as exc:
        raise DesignerError(
            "Check the synthetic fixtures, agent and pinned versions."
        ) from exc

    child = checkpoint.get("child") if checkpoint else None
    status = checkpoint["status"] if checkpoint else "running"
    # Internal suspension during a child call is separate from a policy review.
    if checkpoint and status == "interrupted" and child:
        if child["status"] != "completed":
            status = child["status"]
        elif checkpoint.get("returning"):
            status = "running"
    if (
        type(approve) is not bool
        or status not in ("running", "interrupted")
        or approve != (status == "interrupted")
    ):
        raise DesignerError("Approve only an interrupted synthetic review.")
    calls: list[str] = []
    nested: _Row | None = None

    def task(ctx: WorkflowContext) -> _Row:
        nonlocal child, nested
        name = ctx.node_name
        binding = config["bindings"].get(name)
        if not binding:
            return dict(config["outputs"].get(name, {}))
        writes = document["graph"]["nodes"][name].get("writes", [])
        version = binding["version"]
        if binding["kind"] == "agent":
            turn = runtime.execute(targets[name], binding["topic"], [])
            calls.append(f"{name} · agent v{version} · {turn['outcome']}")
            if not turn["passed"]:
                raise PermissionError("Agent declined the synthetic request.")
            return dict.fromkeys(writes, turn["output"])
        if child is None:
            keys = targets[name].graph._spec["inputs"]
            inputs = {key: ctx.state[key] for key in keys}
            child, nested = _run(targets[name], inputs, None, False, lambda c: {})
            if child["status"] == "failed":
                calls.append(f"{name} · graph v{version} · failed")
                calls.extend(nested["calls"])
                raise PermissionError("Child start denied.")
            raise WorkflowPause({})
        projected = {key: child["state"][key] for key in writes}
        calls.append(f"{name} · graph v{version} · returned")
        return projected

    if child and child["status"] != "completed" and checkpoint:
        name = checkpoint["next_node"]
        binding = config["bindings"][name]
        child, nested = _run(
            targets[name],
            {},
            child,
            approve,
            lambda ctx: dict(binding["outputs"].get(ctx.node_name, {})),
        )
        snapshot = dict(checkpoint)
        event = nested
    else:
        snapshot, event = _run(plan, config["inputs"], checkpoint, approve, task)
        if (
            child
            and child["status"] == "completed"
            and event["status"] != "interrupted"
        ):
            child = None
    if nested and snapshot["status"] != "failed":
        name = snapshot["next_node"]
        version = config["bindings"][name]["version"]
        path = f"{name}/{nested['next']}" if nested["next"] else name
        calls.append(f"{path} · graph v{version} · {nested['status']}")
        event = dict(
            nested, next=path, step=snapshot["step_count"], childVersion=version
        )
        if nested["status"] == "completed":
            event["status"] = "running"
            snapshot["returning"] = True
    if child:
        snapshot["child"] = child
    event["calls"] = calls + event["calls"]
    return snapshot, event
