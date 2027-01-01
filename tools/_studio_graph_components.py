"""Project-scoped offline graph bindings and guarded, versioned release tests."""

from __future__ import annotations

import json
from copy import deepcopy
from typing import Any, Callable

from maple.autonomy.graph import _typed
from maple.autonomy.workflow import WorkflowContext
from maple.designer.studio import DesignerError, _validate
from maple.durable._guarded import GuardedPlan
from maple.harness.guardrails import _fixtures
from tools import _studio_fleet_runtime as runtime
from tools._studio_ecosystem import Lab
from tools._studio_graph_engine import _require_fields, _run
from tools._studio_graph_threads import _agents, _digest

_Row = dict[str, Any]
_Agents = dict[tuple[str, int], _Row]
_FIELDS = {
    "component-list": {"op", "version"},
    "component-test": {"op", "version", "revision", "bindings", "suite"},
}
_MAX_STEPS = 256


def default_writes(node: _Row, schema: dict[str, str]) -> _Row:
    """Use the same deterministic defaults in evaluations and released handlers."""
    defaults = {"string": "synthetic", "integer": 1, "number": 1, "boolean": False}
    values = {k: defaults[schema[k]] for k in node.get("writes", [])}
    if "supplier_ok" in values and schema["supplier_ok"] == "boolean":
        values["supplier_ok"] = True
    if "select" in node:
        values[node["select"]] = next(iter(node["routes"]))
    return values


def execute(pin: _Row, name: str, state: _Row) -> _Row | None:
    """Execute a validated snapshot without consulting mutable project state."""
    binding = pin.get("bindings", {}).get(name)
    if binding is None:
        return None
    if binding["kind"] == "fixed":
        return dict(binding["values"])
    if binding["kind"] == "map":
        return {dest: state[source] for dest, source in binding["fields"].items()}
    memory = [state[binding["memory"]]] if binding["memory"] else []
    turn = runtime.execute(binding["config"], state[binding["topic"]], memory)
    if not turn["passed"]:
        raise ValueError("Project agent declined the synthetic input.")
    return {binding["output"]: turn["output"]}


def _compile(document: _Row, bindings: _Row, agents: _Agents) -> _Row:
    spec = document["graph"]
    schema = spec["state"]
    nodes = spec["nodes"]
    if type(bindings) is not dict or not bindings.keys() <= nodes.keys():
        raise DesignerError("Choose saved graph tasks.")
    result: _Row = {}
    for name, row in bindings.items():
        node = nodes[name]
        writes = node.get("writes", [])
        if name in document["effects"] or not writes or "fork" in node:
            raise DesignerError("Choose a task that writes fields without effects.")
        if type(row) is not dict:
            raise DesignerError("Check the task binding.")
        if row.get("kind") == "fixed" and row.keys() == {"kind", "values"}:
            values = row["values"]
            _fixtures(values, {}, set())
            if values.keys() != set(writes) or not _typed(values, schema):
                raise DesignerError("Set every declared write to a matching value.")
            if "select" in node and values[node["select"]] not in node["routes"]:
                raise DesignerError("Choose a declared route.")
            result[name] = deepcopy(row)
            continue
        if not ("next" in node or "select" in node):
            raise DesignerError("Use fixed values for parallel branches.")
        if row.get("kind") == "map" and row.keys() == {"kind", "fields"}:
            fields = row["fields"]
            if (
                type(fields) is not dict
                or fields.keys() != set(writes)
                or any(
                    type(src) is not str or schema.get(src) != schema[dest]
                    for dest, src in fields.items()
                )
            ):
                raise DesignerError("Map every write to a field of the same type.")
            _require_fields(spec, name, list(fields.values()))
            result[name] = deepcopy(row)
            continue
        if (
            row.get("kind") != "agent"
            or row.keys() != {"kind", "id", "version", "fingerprint", "topic", "memory"}
            or type(row["id"]) is not str
            or type(row["version"]) is not int
        ):
            raise DesignerError("Select an offline agent revision or field mapping.")
        config = agents.get((row["id"], row["version"]))
        if not config or row["fingerprint"] != _digest(config):
            raise DesignerError("Select an active, matching project agent revision.")
        keys = [row["topic"]]
        if row["memory"] != "":
            if config["memory"] != "session":
                raise DesignerError("Choose an agent with session memory.")
            keys.append(row["memory"])
        if (
            "select" in node
            or len(writes) != 1
            or schema[writes[0]] != "string"
            or any(type(key) is not str or schema.get(key) != "string" for key in keys)
        ):
            raise DesignerError("Map string inputs and one string output for an agent.")
        _require_fields(spec, name, keys)
        result[name] = dict(row, config=config, output=writes[0])
    return result


def _validate_cases(spec: _Row, suite: list[_Row]) -> None:
    if type(suite) is not list or not 1 <= len(suite) <= 8:
        raise DesignerError("Supply one to eight test cases.")
    for case in suite:
        if type(case) is not dict or case.keys() != {"inputs", "expect", "contains"}:
            raise DesignerError("Each case needs inputs, expect and contains.")
        inputs, expect, contains = case["inputs"], case["expect"], case["contains"]
        _fixtures(
            inputs, {"expect": expect, "contains": contains}, {"expect", "contains"}
        )
        if inputs.keys() != set(spec["inputs"]) or not _typed(inputs, spec["state"]):
            raise DesignerError("Match the saved graph inputs and types.")
        if (
            not (expect or contains)
            or not _typed(expect, spec["state"])
            or any(
                spec["state"].get(key) != "string"
                or type(value) is not str
                or not value
                for key, value in contains.items()
            )
        ):
            raise DesignerError(
                "Check expected values or required text against the schema."
            )


def _evaluate(plan: GuardedPlan, pin: _Row, case: _Row) -> _Row:
    spec = plan.graph._spec
    covered: set[str] = set()
    edges: set[str] = set()

    def handler(ctx: WorkflowContext) -> _Row:
        writes = execute(pin, ctx.node_name, dict(ctx.state))
        if writes is None:
            return default_writes(spec["nodes"][ctx.node_name], spec["state"])
        return writes

    snapshot = None
    # A synthetic policy pause costs one additional boundary per node at most.
    for _ in range(2 * _MAX_STEPS + 1):
        approve = snapshot is not None and snapshot["status"] == "interrupted"
        snapshot, event = _run(plan, case["inputs"], snapshot, approve, handler)
        covered.update(event["nodes"])
        edges.update(event["edges"])
        if snapshot["status"] not in ("running", "interrupted"):
            break
    assert snapshot is not None
    state = snapshot["state"]
    missed = [key for key, value in case["expect"].items() if state.get(key) != value]
    missed.extend(
        key
        for key, value in case["contains"].items()
        if value not in state.get(key, "")
    )
    return dict(
        passed=snapshot["status"] == "completed" and not missed,
        status=snapshot["status"],
        missed=sorted(set(missed)),
        covered=sorted(covered),
        edges=sorted(edges),
    )


class Components:
    """Call under one lifecycle lock. Reserve one shared work unit per case."""

    def __init__(self) -> None:
        self._results: dict[int, _Row] = {}
        self.persist: Callable[[int, _Row], None] | None = None

    def recipe(self, version: int) -> _Row:
        """Transport author input only, with no resolved project configuration."""
        return dict(deepcopy(self._results.get(version, {}).get("recipe", {})))

    def pin(self, lab: Lab, version: int, document: _Row) -> _Row:
        """Resolve exact active revisions again before creating a detached release."""
        result = self._results.get(version)
        if not result:
            return {}
        if not result["evidence"]["passed"] or result["document"] != _digest(document):
            raise DesignerError(
                "Pass the component suite and cover all bindings first."
            )
        recipe = self.recipe(version)
        with lab._lock:
            bindings = _compile(document, recipe["bindings"], _agents(lab._fleet))
        return dict(
            bindings=bindings,
            suite=recipe["suite"],
            evidence=deepcopy(result["evidence"]),
        )

    def request(self, lab: Lab, role: str, body: _Row) -> _Row:
        """List saved evidence or replace a suite by a revision-checked evaluation."""
        op = body.get("op") if type(body) is dict else None
        if role not in ("author", "reviewer") or (
            role != "author" and op != "component-list"
        ):
            raise PermissionError
        if type(op) is not str or op not in _FIELDS or body.keys() != _FIELDS[op]:
            return dict(error="Check the component operation and fields.")
        version = body["version"]
        if type(version) is not int or not 1 <= version <= 2**53 - 1:
            return dict(error="Choose a saved version.")
        doc = lab.graph_request(*lab.scope, role, dict(op="get", version=version)).get(
            "document"
        )
        if not doc:
            return dict(error="Choose a saved project version.")
        result = self._results.get(version, {})
        revision = result.get("revision", 0)
        if role == "reviewer":
            return dict(revision=revision, evidence=deepcopy(result.get("evidence")))
        with lab._lock:
            agents = _agents(lab._fleet)
            if op == "component-test":
                if type(body["revision"]) is not int or body["revision"] != revision:
                    return dict(
                        error="Tests changed. Reopen components before editing."
                    )
                try:
                    result = self._test(lab, doc, body, agents)
                except DesignerError as exc:
                    return dict(error=str(exc))
                except (ValueError, TypeError, RecursionError):
                    return dict(
                        error="Check the typed synthetic fixtures and bindings."
                    )
                if self.persist:
                    self.persist(version, result)
                self._results[version] = result
            choices = [
                dict(
                    id=key,
                    version=rev,
                    fingerprint=_digest(config),
                    **{
                        field: config[field]
                        for field in (
                            "name",
                            "model",
                            "tool",
                            "knowledge",
                            "memory",
                            "guardrail",
                            "skill",
                            "pattern",
                        )
                    },
                )
                for (key, rev), config in agents.items()
            ]
            return dict(
                revision=result.get("revision", 0),
                agents=choices,
                evidence=deepcopy(result.get("evidence")),
                **self.recipe(version),
            )

    def _test(self, lab: Lab, doc: _Row, body: _Row, agents: _Agents) -> _Row:
        if doc["graph"].get("max_steps", 100) > _MAX_STEPS:
            raise DesignerError("Choose a graph with at most 256 steps.")
        if len(json.dumps(body, allow_nan=False)) > 32768:
            raise DesignerError("Keep the suite within 32 KiB.")
        plan = _validate(doc)
        suite = body["suite"]
        _validate_cases(doc["graph"], suite)
        bindings = _compile(doc, body["bindings"], agents)
        if lab._paused or lab._count + len(suite) > lab._quota:
            raise DesignerError(
                "Work paused or budget exhausted. Check the project budget."
            )
        lab._count += len(suite)
        results = [_evaluate(plan, dict(bindings=bindings), case) for case in suite]
        covered = sorted({node for row in results for node in row["covered"]})
        uncovered = sorted(bindings.keys() - set(covered))
        recipe = deepcopy(dict(bindings=body["bindings"], suite=suite))
        evidence = dict(
            passed=all(row["passed"] for row in results) and not uncovered,
            cases=len(suite),
            covered=covered,
            uncovered=uncovered,
            total=len(doc["graph"]["nodes"]),
            results=results,
            digest=_digest(dict(document=doc, recipe=recipe, results=results)),
            bindings=[
                dict(
                    node=name,
                    kind=row["kind"],
                    id=row.get("id"),
                    version=row.get("version"),
                )
                for name, row in bindings.items()
            ],
        )
        return dict(
            revision=body["revision"] + 1,
            document=_digest(doc),
            recipe=recipe,
            evidence=evidence,
        )
