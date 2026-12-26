# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Local operations only. No network, real credentials or live approvals."""

import asyncio
import json
from typing import Any
from unittest.mock import Mock

import pytest

from maple.autonomy.guardrails import Guardrails, StagePolicy
from maple.autonomy.workflow import WorkflowContext
from maple.connect.contract import ConnectError, Operation
from maple.connect.gateway import Gateway
from maple.connect.guardrails import extension_tool, graph_node

NAME = "local.lookup"
GRANT = ("org", "reader", NAME)
BIND = dict(tenant="org", actor="reader", name=NAME)
ARGS = {"key": "allowed"}


def binding(
    stage: str = "tool.before", effect: str = "deny", **options: Any
) -> Guardrails:
    rule = dict(
        id="gate",
        stage=stage,
        target=NAME,
        effect=effect,
        when=dict(key="key", op="eq", value="private"),
    )
    policy = StagePolicy(
        json.dumps(
            dict(schema=1, tenant="org", revision="v1", stages=[stage], rules=[rule])
        )
    )
    return Guardrails("org", policy, **options)


@pytest.mark.parametrize("effect", ["deny", "require_approval"])
@pytest.mark.parametrize("stage", ["tool.before", "tool.after"])
def test_direct_registry_and_extension_share_policy(stage: str, effect: str) -> None:
    audit = Mock(return_value=None)
    handler = Mock(return_value={"key": "private"})
    approve, resolve = Mock(return_value=True), Mock(return_value="credential")
    op = Operation(NAME, "Lookup", ("key",), handler, credential="alias")
    gateway = Gateway(
        [op],
        [GRANT],
        audit=audit,
        approve=approve,
        resolve=resolve,
        guardrails=binding(stage, effect),
    )
    args = {"key": "private"}
    registry = gateway.registry(*GRANT[:2])
    with pytest.raises(ConnectError, match="denied"):
        gateway.call(*GRANT, args)
    for result in (
        registry.execute(NAME, args),
        asyncio.run(registry.execute_async(NAME, args)),
        extension_tool(gateway, **BIND).handler(**args),
    ):
        assert result.unwrap_err() == {
            "errorType": "CONNECT_DENIED",
            "message": "Connect request failed.",
        }
    count = 0 if stage == "tool.before" else 4
    assert handler.call_count == approve.call_count == resolve.call_count == count
    assert [call.args[3] for call in audit.call_args_list] == ["start", "denied"] * 4
    assert "private" not in str(audit.call_args_list)


@pytest.mark.parametrize("phase", ["approve", "resolve", "handler"])
def test_revoke_during_host_callbacks(phase: str) -> None:
    calls: list[str] = []

    def record(step: str, value: Any) -> Any:
        calls.append(step)
        return value

    guard = binding(current_revision=lambda: "v2" if phase in calls else "v1")
    op = Operation(
        NAME,
        "Lookup",
        ("key",),
        lambda *_: record("handler", "value"),
        credential="alias",
    )
    gateway = Gateway(
        [op],
        [GRANT],
        audit=lambda *_: None,
        guardrails=guard,
        approve=lambda *_: record("approve", True),
        resolve=lambda *_: record("resolve", "credential"),
    )
    with pytest.raises(ConnectError, match="denied"):
        gateway.call(*GRANT, ARGS)
    assert calls[-1] == phase


def test_guard_cannot_grant_or_replace_approval() -> None:
    handler = Mock()
    op = Operation(NAME, "Lookup", ("key",), handler)
    gateway = Gateway(
        [op],
        [GRANT, ("other", "reader", NAME)],
        audit=lambda *_: None,
        guardrails=binding(),
    )
    for tenant, actor in [("org", "reader"), ("other", "reader"), ("org", "guest")]:
        with pytest.raises(ConnectError, match="denied"):
            gateway.call(tenant, actor, NAME, ARGS)
    assert gateway.search("other", "reader") == []
    handler.assert_not_called()


def test_graph_and_extension_require_guard_and_grant() -> None:
    op = Operation(
        NAME, "Lookup", ("key",), lambda args, _: args["key"], approval=False
    )
    for guard, grants in [(None, [GRANT]), (binding(), [])]:
        gateway = Gateway([op], grants, audit=lambda *_: None, guardrails=guard)
        with pytest.raises(ConnectError, match="denied"):
            extension_tool(gateway, **BIND)
        with pytest.raises(ConnectError, match="denied"):
            graph_node(gateway, **BIND, fields=("key",), output="value")


def test_graph_projects_only_named_fields_and_checks_each_call() -> None:
    handler = Mock(return_value="found")
    op = Operation(NAME, "Lookup", ("key",), handler, approval=False)
    gateway = Gateway([op], [GRANT], audit=lambda *_: None, guardrails=binding())
    node = graph_node(gateway, **BIND, fields=("key",), output="value")
    assert node(WorkflowContext({**ARGS, "extra": "hidden"}, "r", "n")) == {
        "value": "found"
    }
    with pytest.raises(ConnectError, match="denied"):
        node(WorkflowContext({"key": "private"}, "r", "n"))
    handler.assert_called_once_with(ARGS, None)


def test_outage_and_invalid_guard_fail_before_execution() -> None:
    handler = Mock()
    op = Operation(NAME, "Lookup", ("key",), handler, approval=False)
    with pytest.raises(ConnectError, match="invalid"):
        Gateway([op], [GRANT], audit=lambda *_: None, guardrails=Mock())
    guard = binding(current_revision=Mock(side_effect=RuntimeError("private")))
    gateway = Gateway([op], [GRANT], audit=lambda *_: None, guardrails=guard)
    with pytest.raises(ConnectError, match="denied"):
        gateway.call(*GRANT, ARGS)
    handler.assert_not_called()


def test_graph_invalid_arguments_stop_before_execution() -> None:
    handler = Mock()
    op = Operation(NAME, "Lookup", ("key",), handler, approval=False)
    gateway = Gateway([op], [GRANT], audit=lambda *_: None, guardrails=binding())
    with pytest.raises(ConnectError, match="invalid"):
        graph_node(gateway, **BIND, fields=("other",), output="value")
    with pytest.raises(ConnectError, match="invalid"):
        graph_node(gateway, **BIND, fields=("key",), output="/")
    node = graph_node(gateway, **BIND, fields=("key",), output="value")
    with pytest.raises(ConnectError, match="invalid"):
        node(WorkflowContext({}, "r", "n"))
    handler.assert_not_called()


@pytest.mark.parametrize("stage", ["tool.before", "tool.after"])
def test_projector_cannot_mutate_arguments_or_output(stage: str) -> None:
    def project(stage: str, target: str, data: Any) -> Any:
        facts = data.copy()
        data.clear()
        return facts

    handler = Mock(return_value=ARGS)
    op = Operation(NAME, "Lookup", ("key",), handler, approval=False)
    gateway = Gateway(
        [op], [GRANT], audit=lambda *_: None, guardrails=binding(stage, facts=project)
    )
    assert gateway.call(*GRANT, ARGS) == {"key": "allowed"}
    handler.assert_called_once_with({"key": "allowed"}, None)
