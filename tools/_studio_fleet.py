"""Disposable Studio agent catalog (ADR 273). The owning Lab serializes requests."""

from __future__ import annotations

from collections import deque
from copy import deepcopy
from typing import Any, Dict

from tools import _studio_fleet_runtime as runtime
from tools._studio_directory import Conflict

_Record = Dict[str, Any]
_ENVIRONMENTS = ("staging", "release")
_CONFIG = "name pattern model tool skill knowledge memory guardrail prompt"
_FIELDS = {
    "create": _CONFIG,
    "save": _CONFIG,
    "clone": "name",
    "restore": "version",
    "archive": "",
    "unarchive": "",
    "test": "topic",
    "preview": "config",
    "suite": "",
    "stage": "replicas",
    "submit": "replicas",
    "decide": "approve",
    "cancel": "",
    "promote": "",
    "operate": "environment action",
    "invoke": "environment topic",
}


def _require(condition: object, message: str) -> None:
    if not condition:
        raise Conflict(message)


def _validate(op: str, fields: _Record) -> None:
    expected = _FIELDS[op]
    if not isinstance(fields, dict):
        raise ValueError("Invalid agent fields")
    if op in ("create", "save") and "builder" in fields:
        expected += " builder"
    if op == "operate" and fields.get("action") == "scale":
        expected += " replicas"
    if fields.keys() != set(expected.split()):
        raise ValueError("Invalid agent fields")
    for key, value in fields.items():
        if key in ("replicas", "version"):
            if type(value) is not int or not 1 <= value <= (
                4 if key == "replicas" else 32
            ):
                raise ValueError("Invalid agent count or version")
        elif key == "approve":
            if type(value) is not bool:
                raise ValueError("Invalid decision")
        elif key in ("builder", "config"):
            if not isinstance(value, dict):
                raise ValueError("Expected an agent definition")
        elif not isinstance(value, str):
            raise ValueError("Expected text")
    if "environment" in fields and fields["environment"] not in _ENVIRONMENTS:
        raise ValueError("Unknown environment")
    if op == "operate" and fields["action"] not in (
        "start",
        "stop",
        "restart",
        "rollback",
        "scale",
    ):
        raise ValueError("Unknown operation")


def _slot(
    previous: _Record | None, version: int, replicas: int, generation: int
) -> _Record:
    return dict(
        version=version,
        replicas=replicas,
        capacity=replicas,
        running=True,
        generation=generation,
        previous=(
            {k: previous[k] for k in ("version", "replicas", "capacity")}
            if previous
            else None
        ),
        _sessions=[[] for _ in range(replicas)],
        _cursor=0,
    )


def _operate(agent: _Record, fields: _Record, generation: int) -> None:
    env, action = fields["environment"], fields["action"]
    slot = agent[env]
    _require(slot, "Deploy the agent first")
    if action == "rollback":
        prior = slot["previous"]
        if not prior:
            agent[env] = None
            return
        slot.update(prior, previous=None)
    elif action == "scale":
        replicas = fields["replicas"]
        if env == "release":
            _require(replicas <= slot["capacity"], "Exceeds approved capacity")
        else:
            slot["capacity"] = replicas
        slot["replicas"] = replicas
    else:
        _require(
            action == "restart" or slot["running"] == (action == "stop"),
            "Already in requested state",
        )
        slot["running"] = action != "stop"
    slot.update(
        generation=generation,
        _cursor=0,
        _sessions=[[] for _ in range(slot["replicas"])],
    )


def _run(agent: _Record, fields: _Record) -> None:
    env = fields.get("environment", "test")
    if env == "test":
        version = len(agent["versions"])
        history = agent["_test"]
    else:
        slot = agent[env]
        _require(slot and slot["running"], "Start the deployment first")
        version = slot["version"]
        index = slot["_cursor"]
        history = slot["_sessions"][index]
    config = agent["versions"][version - 1]
    topic = fields["topic"]
    result = runtime.execute(config, topic, history.copy())
    if result["passed"] and config["memory"] == "session":
        history[:] = (history + [topic])[-4:]
    metrics = agent["metrics"]
    metrics["runs"] += 1
    metrics["failures"] += int(not result["passed"])
    metrics["totalMs"] += result["elapsedMs"]
    for key in ("tokens", "costMicros"):
        metrics[key] += result[key]
    if env == "test":
        agent["test"] = dict(result, version=version)
        if not result["passed"]:
            agent["suite"] = None
        if (agent["review"] or {}).get("state") in ("pending", "approved"):
            agent["review"] = None
    else:
        slot["_cursor"] = (index + 1) % slot["replicas"]
        agent["last"] = dict(
            result,
            version=version,
            environment=env,
            instance=index + 1,
            generation=slot["generation"],
        )


def _suite_size(config: _Record) -> int:
    cases = config.get("builder", {}).get("cases", [])
    if not cases:
        raise ValueError("Add test cases first")
    return len(cases)


def _suite(agent: _Record) -> None:
    version = len(agent["versions"])
    report = runtime.run_suite(agent["versions"][-1])
    results = report["results"]
    answer = next(row for row in results if row["expect"] == "answer")
    matched = sum(row["matched"] for row in results)
    agent["suite"] = dict(report, version=version)
    agent["test"] = dict(
        answer,
        version=version,
        passed=report["passed"],
        reason=f"{matched} of {len(results)} cases matched",
    )
    if (agent["review"] or {}).get("state") in ("pending", "approved"):
        agent["review"] = None
    metrics = agent["metrics"]
    metrics["runs"] += len(results)
    metrics["failures"] += len(results) - matched
    metrics["totalMs"] += report["elapsedMs"]
    for key in ("tokens", "costMicros"):
        metrics[key] += report[key]


def _redact(agent: _Record) -> None:
    for config in agent["versions"]:
        if builder := config.get("builder"):
            config["builder"] = dict(
                instructionsBytes=len(builder["instructions"].encode()),
                referenceBytes=len(builder["reference"].encode()),
                refuseCount=len(builder["refuse"]),
                caseCount=len(builder["cases"]),
                inputBytes=builder["inputBytes"],
                outputBytes=builder["outputBytes"],
            )
    measurements = ("outcome", "tokens", "costMicros", "elapsedMs")
    if suite := agent["suite"]:
        suite["results"] = [
            {k: row[k] for k in ("name", "expect", "matched", *measurements)}
            for row in suite["results"]
        ]
    for key in ("test", "last"):
        if run := agent[key]:
            allowed = (
                "version",
                "passed",
                "reason",
                "environment",
                "generation",
                "instance",
                *measurements,
            )
            agent[key] = {k: run[k] for k in allowed if k in run}


def _deploy(agent: _Record, op: str, fields: _Record, generation: int) -> None:
    version, test, review = len(agent["versions"]), agent["test"], agent["review"]
    _require(
        test and test["version"] == version and test["passed"],
        "Pass a current test first",
    )
    if agent["versions"][-1].get("builder", {}).get("cases"):
        suite = agent["suite"]
        _require(
            suite and suite["version"] == version and suite["passed"],
            "Pass this version's suite first",
        )
    if op == "stage":
        agent["staging"] = _slot(
            agent["staging"], version, fields["replicas"], generation
        )
        return
    stage = agent["staging"]
    _require(
        stage and stage["version"] == version and stage["running"],
        "Stage this version first",
    )
    if op == "submit":
        agent["review"] = dict(
            version=version, replicas=fields["replicas"], state="pending"
        )
    else:
        _require(
            review and review["version"] == version and review["state"] == "approved",
            "Approval required",
        )
        agent["release"] = _slot(
            agent["release"], version, review["replicas"], generation
        )
        review["state"] = "promoted"


class Fleet:
    """One private lab. Call under the Lab lock with authenticated role and limits."""

    def __init__(self) -> None:
        self._agents: dict[str, _Record] = {}
        self._revision = 0
        self._journal: deque[_Record] = deque(maxlen=256)

    def request(self, role: str, body: _Record, limits: _Record) -> _Record:
        """Read a detached snapshot or apply one revision-checked command."""
        if role not in ("author", "reviewer"):
            raise PermissionError("Agent access denied")
        if not isinstance(body, dict):
            raise ValueError("Expected an agent command")
        units = 0
        preview = None
        if body:
            if body.keys() != {"op", "revision", "id", "fields"}:
                raise ValueError("Invalid agent command")
            op, revision, key, fields = (
                body["op"],
                body["revision"],
                body["id"],
                body["fields"],
            )
            if (
                not isinstance(op, str)
                or op not in _FIELDS
                or not isinstance(key, str)
                or type(revision) is not int
            ):
                raise ValueError("Invalid agent command")
            if (op == "decide") != (role == "reviewer"):
                raise PermissionError("Agent action denied")
            if (op in ("create", "preview")) != (key == ""):
                raise ValueError("Invalid agent id")
            _validate(op, fields)
            _require(revision == self._revision, "Refresh agents before editing")
            if op == "preview":
                runtime.validate(fields["config"])
                units = _suite_size(fields["config"])
            elif op == "suite":
                _require(key in self._agents, "Unknown agent")
                units = _suite_size(self._agents[key]["versions"][-1])
            elif op in ("test", "stage", "promote", "invoke"):
                units = 1
            if units:
                _require(
                    not limits["paused"] and limits["used"] + units <= limits["limit"],
                    "Work budget unavailable",
                )
            if op in ("stage", "submit", "promote", "invoke") or (
                op == "operate" and fields["action"] not in ("stop", "rollback")
            ):
                _require(limits["staging"], "Deployments disabled")
            if op == "preview":
                preview = runtime.run_suite(fields["config"])
                target = ""
            else:
                target = self._apply(key, op, fields)
            self._revision += 1
            entry = dict(revision=self._revision, op=op, id=target, role=role)
            for name in ("environment", "action", "replicas", "approve"):
                if name in fields:
                    entry[name] = fields[name]
            self._journal.appendleft(entry)
        agents = deepcopy(list(self._agents.values()))
        for agent in agents:
            del agent["_test"]
            for env in _ENVIRONMENTS:
                if agent[env]:
                    del agent[env]["_sessions"], agent[env]["_cursor"]
            if role == "reviewer":
                _redact(agent)
        result: _Record = dict(
            _units=units,
            revision=self._revision,
            agents=agents,
            audit=deepcopy(list(self._journal)[:32]),
        )
        if preview is not None:
            result["preview"] = preview
        return result

    def _check_config(self, key: str, config: _Record) -> None:
        runtime.validate(config)
        for other, agent in self._agents.items():
            if (
                other != key
                and config["name"].casefold()
                == agent["versions"][-1]["name"].casefold()
            ):
                raise Conflict("Agent name already in use")

    def _create(self, config: _Record) -> str:
        _require(len(self._agents) < 16, "Agent limit reached")
        self._check_config("", config)
        key = f"agent-{len(self._agents) + 1}"
        self._agents[key] = dict(
            id=key,
            versions=[deepcopy(config)],
            archived=False,
            review=None,
            staging=None,
            release=None,
            test=None,
            suite=None,
            last=None,
            _test=[],
            metrics=dict(runs=0, failures=0, tokens=0, costMicros=0, totalMs=0),
        )
        return key

    def _apply(self, key: str, op: str, fields: _Record) -> str:
        if op == "create":
            return self._create(fields)
        _require(key in self._agents, "Unknown agent")
        agent = self._agents[key]
        _require(agent["archived"] == (op == "unarchive"), "Check archive status")
        versions = agent["versions"]
        review = agent["review"]
        state = review["state"] if review else None
        if op == "clone":
            return self._create(dict(versions[-1], **fields))
        if state in ("pending", "approved"):
            _require(
                op not in ("submit", "stage"), "Cancel review before changing staging"
            )
            if op == "operate" and fields["environment"] == "staging":
                _require(
                    fields["action"] in ("stop", "rollback"),
                    "Cancel review before changing staging",
                )
        if op in ("archive", "unarchive"):
            _require(
                state != "pending"
                and not any(agent[e] and agent[e]["running"] for e in _ENVIRONMENTS),
                "Resolve pending review and stop deployments",
            )
            agent["archived"] = op == "archive"
        elif op in ("save", "restore"):
            _require(state != "pending", "Review pending")
            _require(len(versions) < 32, "Version limit reached")
            config = fields
            if op == "restore":
                _require(fields["version"] <= len(versions), "Unknown version")
                config = versions[fields["version"] - 1]
            self._check_config(key, config)
            versions.append(deepcopy(config))
            agent.update(review=None, test=None, suite=None, _test=[])
        elif op == "cancel":
            _require(state in ("pending", "approved"), "No open review")
            agent["review"] = None
        elif op == "decide":
            _require(state == "pending", "No pending review")
            review["state"] = "approved" if fields["approve"] else "rejected"
        elif op == "suite":
            _suite(agent)
        elif op in ("test", "invoke"):
            _run(agent, fields)
        elif op == "operate":
            _operate(agent, fields, self._revision + 1)
            if fields["environment"] == "staging" and state in ("pending", "approved"):
                agent["review"] = None
        else:
            _deploy(agent, op, fields, self._revision + 1)
        return key
