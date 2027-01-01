"""Real guarded Studio boundaries, parent/child recovery and offline turns."""

from __future__ import annotations

import json
from typing import Any

import pytest

from maple.designer.studio import DesignerError
from tools import _studio_fleet_runtime as runtime
from tools._studio_graph_engine import step

_Row = dict[str, Any]


def _graph(name: str, nodes: _Row, gate: str, effect: str = "deny") -> _Row:
    return dict(
        graph=dict(
            version=1,
            name=name,
            entry=next(iter(nodes)),
            nodes=nodes,
            state=dict(amount="integer", route="string", duplicate="boolean"),
            inputs=["amount"],
            required_stages=["node.enter"],
        ),
        policy=dict(
            schema=1,
            revision="r1",
            tenant="studio",
            stages=["node.enter"],
            rules=[
                dict(
                    id="gate",
                    stage="node.enter",
                    target=gate,
                    effect=effect,
                    when=dict(
                        key="amount",
                        op="gte",
                        value=10000 if effect == "require_approval" else 50000,
                    ),
                )
            ],
        ),
        effects=[],
        positions={},
    )


def _parent() -> _Row:
    return _graph(
        "expense",
        {
            "prepare": {"next": "review"},
            "review": {"writes": ["route"], "next": "__end__"},
        },
        "review",
    )


def _child(version: int) -> _Row:
    assert version == 7
    child = _graph(
        "invoice",
        {
            "receive": dict(fork=["check", "verify"], join="assess"),
            "check": dict(writes=["duplicate"]),
            "verify": {},
            "assess": dict(writes=["route"], next="pay"),
            "pay": dict(next="__end__"),
        },
        "pay",
        "require_approval",
    )
    child["effects"] = ["pay"]
    child["policy"]["rules"].append(
        dict(
            id="duplicate",
            stage="node.enter",
            target="pay",
            effect="deny",
            when=dict(key="duplicate", op="eq", value=True),
        )
    )
    return child


def _config() -> _Row:
    return dict(
        inputs={"amount": 10000},
        outputs={},
        bindings={
            "review": dict(
                kind="graph",
                version=7,
                outputs={"assess": {"route": "PRIVATE"}, "check": {"duplicate": False}},
            )
        },
    )


def _agent(identifier: str, version: int) -> _Row:
    assert (identifier, version) == ("agent-1", 2)
    return dict(
        name="test",
        pattern="researcher",
        model="concise",
        tool="lookup",
        skill="summarize",
        knowledge="access",
        memory="off",
        guardrail="citations",
        prompt="Find {topic}",
    )


def _advance(
    config: _Row, prior: _Row | None = None, approve: bool = False
) -> tuple[_Row, _Row]:
    snapshot, event = step(_parent(), config, prior, approve, _child, _agent)
    assert "request_id" not in json.dumps(snapshot)
    assert "PRIVATE" not in json.dumps(event)
    return json.loads(json.dumps(snapshot)), event


@pytest.mark.parametrize(
    "invalid",
    [
        {"version": True},
        {"kind": "tool"},
        {"bindings": {}},
        {"outputs": {"check": {"duplicate": 1}}},
    ],
)
def test_bad_binding_rejected_before_start(invalid: _Row) -> None:
    config = _config()
    config["bindings"]["review"].update(invalid)
    with pytest.raises(DesignerError):
        _advance(config)


def test_binding_and_input_validation() -> None:
    config = _config()
    bad_configs: list[_Row] = [
        dict(inputs=None),
        dict(inputs={"amount": False}),
        dict(outputs={"review": {}}),
        dict(bindings=[]),
        dict(outputs=[]),
        dict(inputs={"amount": 1 << 1025}),
        dict(outputs={"prepare": {"field": []}}),
    ]
    for invalid in bad_configs:
        with pytest.raises(DesignerError):
            _advance(dict(config, **invalid))
    parent = _parent()
    parent["effects"] = ["review"]
    with pytest.raises(DesignerError):
        step(parent, config, None, False, _child, _agent)
    parent["effects"] = []
    parent["graph"]["state"]["route"] = "integer"
    with pytest.raises(DesignerError):
        step(parent, config, None, False, _child, _agent)


def test_child_recovers_separately_and_projects_only_declared_fields() -> None:
    config = _config()
    prior = None
    for expected in [
        "prepare",
        "review",
        "review/receive",
        "review/assess",
        "review/pay",
        "review/pay",
    ]:
        prior, event = _advance(config, prior)
        assert event["next"] == expected
        if expected == "review/assess":
            assert event["nodes"] == ["receive", "check", "verify"]
            assert event["writes"] == ["duplicate"]
            assert len(event["edges"]) == 4
        assert prior["state"] == {"amount": 10000}
    assert event["status"] == "interrupted"
    with pytest.raises(DesignerError):
        _advance(config, prior)
    finished, event = _advance(config, prior, True)
    assert event["nodes"] == ["pay"] and event["status"] == "running"
    final, event = _advance(config, finished)
    assert event["status"] == "completed"
    assert final["state"] == {"amount": 10000, "route": "PRIVATE"}
    assert final["completed_nodes"] == ["prepare", "review"] and "child" not in final
    with pytest.raises(DesignerError):
        _advance(config, final)


@pytest.mark.parametrize("amount,count", [(10000, 6), (50000, 3)])
def test_each_policy_can_deny_without_leaking_writes(amount: int, count: int) -> None:
    config = _config()
    config["inputs"]["amount"] = amount
    config["bindings"]["review"]["outputs"]["check"]["duplicate"] = True
    prior = None
    for _ in range(count):
        prior, event = _advance(config, prior)
    assert event["status"] == "failed" and event["writes"] == []
    expected = "pay" if amount == 10000 else "review"
    assert f"{expected} · node.enter · denied" in event["calls"]
    assert prior and prior["state"] == {"amount": amount}


def test_agent_result_and_refusal_do_not_replay_prefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    execute = runtime.execute
    calls: list[str] = []

    def counted(config: _Row, topic: str, history: list[str]) -> _Row:
        calls.append(topic)
        return execute(config, topic, history)

    monkeypatch.setattr(runtime, "execute", counted)
    config = _config()
    config["bindings"] = dict(
        prepare=dict(kind="agent", id="agent-1", version=2, topic="access"),
        review=dict(kind="agent", id="agent-1", version=2, topic="access details"),
    )
    start, _ = _advance(config)
    with pytest.raises(DesignerError):
        _advance(config, start, True)
    middle, _ = _advance(config, start)
    for _ in range(2):
        final, event = _advance(config, middle)
        assert event["status"] == "completed"
        assert (
            final["state"]["route"]
            == execute(_agent("agent-1", 2), "access details", [])["output"]
        )
    assert calls == ["access", "access details", "access details"]
    config["bindings"]["prepare"]["topic"] = "unsafe"
    start, _ = _advance(config)
    failed, event = _advance(config, start)
    assert "refuse" in event["calls"][0]
    assert event["status"] == "failed" and "route" not in failed["state"]


def test_parent_and_child_reviews_do_not_share_grants() -> None:
    parent = _parent()
    parent["policy"]["rules"][0].update(
        effect="require_approval", when=dict(key="amount", op="gte", value=1)
    )
    prior = None
    gates = []
    approve = False
    for _ in range(12):
        prior, event = step(parent, _config(), prior, approve, _child, _agent)
        if event["status"] == "completed":
            break
        approve = event["status"] == "interrupted"
        if approve:
            gates.append(event["next"])
        if prior.get("returning"):
            with pytest.raises(DesignerError):
                step(parent, _config(), prior, True, _child, _agent)
    assert gates == ["review", "review/pay", "review"]
    assert event["status"] == "completed"


@pytest.mark.parametrize("stage", ["run.recover", "checkpoint.save"])
def test_denied_boundary_keeps_last_committed_state(stage: str) -> None:
    parent = _parent()
    parent["graph"]["nodes"]["prepare"]["writes"] = ["duplicate"]
    parent["policy"]["stages"].append(stage)
    parent["policy"]["rules"].append(
        dict(
            id="boundary",
            stage=stage,
            target="prepare",
            effect="deny",
            when=dict(
                key="step_count", op="gte", value=int(stage == "checkpoint.save")
            ),
        )
    )
    config = _config()
    config["outputs"] = {"prepare": {"duplicate": True}}
    start, event = step(parent, config, None, False, _child, _agent)
    assert event["status"] == "running"
    stopped, event = step(parent, config, start, False, _child, _agent)
    assert event["status"] == "failed" and stopped["state"] == start["state"]
    assert not (event["writes"] or event["edges"] or event["nodes"])
    assert f"prepare · {stage} · denied" in event["calls"]


def test_fork_and_branch_cannot_dispatch_an_agent() -> None:
    for name in ("receive", "verify"):
        config = _config()
        config["outputs"] = config["bindings"]["review"]["outputs"]
        config["bindings"] = {
            name: dict(kind="agent", id="agent-1", version=2, topic="access")
        }
        with pytest.raises(DesignerError):
            step(_child(7), config, None, False, _child, _agent)


def test_bounded_cycle_stops_without_an_extra_invocation() -> None:
    parent = _parent()
    parent["graph"].update(max_steps=2)
    parent["graph"]["nodes"]["review"]["next"] = "prepare"
    config = dict(
        inputs={"amount": 1}, bindings={}, outputs={"review": {"route": "again"}}
    )
    prior = None
    for expected in ["running", "running", "running", "failed"]:
        prior, event = step(parent, config, prior, False, _child, _agent)
        assert event["status"] == expected
    assert (
        event["step"] == 2
        and prior
        and prior["completed_nodes"] == ["prepare", "review"]
    )


def test_denied_parent_resume_is_terminal_after_child_return() -> None:
    parent = _parent()
    parent["policy"]["stages"].append("run.resume")
    parent["policy"]["rules"].append(
        dict(id="resume", stage="run.resume", target="review", effect="deny")
    )
    config = _config()
    config["inputs"]["amount"] = 1
    prior = None
    for _ in range(7):
        prior, event = step(parent, config, prior, False, _child, _agent)
    assert event["status"] == "failed"
    assert "review · run.resume · denied" in event["calls"]
    with pytest.raises(DesignerError):
        step(parent, config, prior, False, _child, _agent)


@pytest.mark.parametrize("problem", ["missing_input", "missing_return", "bypass"])
def test_projection_requires_writes_on_every_path(problem: str) -> None:
    parent, child, config = _parent(), _child(7), _config()
    spec = child["graph"]
    outputs = config["bindings"]["review"]["outputs"]
    if problem == "missing_input":
        spec["inputs"].append("route")
    elif problem == "missing_return":
        del spec["nodes"]["assess"]["writes"]
        del outputs["assess"]
    else:
        spec["state"]["choice"] = "string"
        spec["nodes"]["receive"]["join"] = "select"
        spec["nodes"]["select"] = dict(
            writes=["choice"], select="choice", routes=dict(full="assess", skip="pay")
        )
        outputs["select"] = dict(choice="full")
    with pytest.raises(DesignerError, match="every path"):
        step(parent, config, None, False, lambda version: child, _agent)


def test_projection_includes_joined_writes_and_reports_child_version() -> None:
    parent = _parent()
    parent["graph"]["nodes"]["review"]["writes"].append("duplicate")
    prior = None
    approve = False
    for _ in range(8):
        prior, event = step(parent, _config(), prior, approve, _child, _agent)
        approve = event["status"] == "interrupted"
        if prior.get("child"):
            assert event["childVersion"] == 7
    assert prior and prior["state"]["duplicate"] is False
    assert event["status"] == "completed" and "childVersion" not in event
