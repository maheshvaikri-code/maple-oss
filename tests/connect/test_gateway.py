"""Policy, failure isolation, and Core boundary tests."""

from dataclasses import replace
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import UUID

import pytest

from maple.connect.contract import ConnectError, Operation
from maple.connect.gateway import Gateway

GRANT = ("org", "reader", "catalog.find")
OP = Operation("catalog.find", "Lookup", ("key",), lambda args, secret: args)
ARGS = {"key": "abc"}


@pytest.mark.parametrize("bad", ["", "a/b", "*", "a\n", 1, "x" * 129])
def test_invalid_identity_never_audited(bad: Any) -> None:
    audit = Mock(return_value=None)
    gateway = Gateway([OP], [GRANT], audit=audit)
    for principal in [(bad, "reader"), ("org", bad)]:
        with pytest.raises(ConnectError, match="invalid"):
            gateway.call(*principal, OP.name, ARGS)
        with pytest.raises(ConnectError, match="invalid"):
            gateway.registry(*principal)
    with pytest.raises(ConnectError, match="invalid"):
        gateway.call("org", "reader", bad, ARGS)
    audit.assert_not_called()


@pytest.mark.parametrize(
    "bad",
    [
        dict(name="find"),
        dict(name="a.B"),
        dict(name="a.b.c"),
        dict(fields=("x", "x")),
        dict(fields=("self",)),
        dict(fields=("cancellation",)),
        dict(fields=("cmd;",)),
        dict(credential=""),
        dict(approval=0),
        dict(description=" "),
        dict(handler=None),
        dict(fields=["foo"]),
    ],
)
def test_malformed_registration(bad: Any) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        Gateway([replace(OP, **bad)], [], audit=Mock(return_value=None))


def test_duplicates_unknown_and_wildcard_grants_rejected() -> None:
    with pytest.raises(ConnectError):
        Gateway([OP, OP], [], audit=Mock(return_value=None))
    for grant in [("*", "reader", OP.name), ("org", "reader", "unknown.op")]:
        with pytest.raises(ConnectError):
            Gateway([OP], [grant], audit=Mock(return_value=None))


def test_exact_grants_discovery_and_dispatch() -> None:
    audit = Mock(return_value=None)
    approve = Mock(return_value=True)
    grants = [GRANT, ("org", "reader", "a.b")]
    gateway = Gateway(
        [OP, replace(OP, name="a.b", description="Other")],
        grants,
        audit=audit,
        approve=approve,
    )
    grants.clear()
    assert [op.name for op in gateway.search("org", "reader")] == ["a.b", OP.name]
    assert [op.name for op in gateway.search("org", "reader", "LOOK")] == [OP.name]
    for principal in [("org", "other"), ("other", "reader")]:
        assert gateway.search(*principal) == []
        assert not gateway.registry(*principal).list_tools()
        with pytest.raises(ConnectError, match="denied"):
            gateway.call(*principal, OP.name, ARGS)
    with pytest.raises(ConnectError, match="denied"):
        gateway.call("org", "reader", "unknown.op", ARGS)
    approve.assert_not_called()
    assert [event.args[3] for event in audit.call_args_list] == ["start", "denied"] * 3


@pytest.mark.parametrize(
    "bad",
    [
        None,
        [],
        {},
        {"key": ""},
        {"key": 0},
        {"key": True},
        {"key": "x" * 1025},
        {"key": "\ud800"},
        {**ARGS, "extra": "x"},
    ],
)
def test_invalid_arguments_precede_approval(bad: Any) -> None:
    audit, approve, resolve = Mock(return_value=None), Mock(), Mock()
    gateway = Gateway(
        [replace(OP, credential="alias")],
        [GRANT],
        audit=audit,
        approve=approve,
        resolve=resolve,
    )
    with pytest.raises(ConnectError, match="invalid"):
        gateway.call(*GRANT, bad)
    assert [event.args[3] for event in audit.call_args_list] == ["start", "invalid"]
    approve.assert_not_called()
    resolve.assert_not_called()


@pytest.mark.parametrize(
    "answer", [None, Mock(return_value=1), Mock(return_value=False)]
)
def test_core_handler_cannot_bypass_approval(answer: Any) -> None:
    resolve, handler = Mock(), Mock()
    gateway = Gateway(
        [replace(OP, credential="alias", handler=handler)],
        [GRANT],
        audit=Mock(return_value=None),
        approve=answer,
        resolve=resolve,
    )
    registry = gateway.registry("org", "reader")
    tool = registry.get(OP.name).unwrap()
    assert tool.requires_approval
    assert tool.handler(**ARGS).is_err()
    assert registry.execute(OP.name, ARGS).is_err()
    assert registry.execute(OP.name, {}).is_err()
    resolve.assert_not_called()
    handler.assert_not_called()


def test_core_binding_snapshot_and_rotation() -> None:
    audit, resolve = Mock(return_value=None), Mock(side_effect=["one", "two"])
    handler = Mock(side_effect=lambda args, secret: args)

    def approve(t: str, a: str, n: str, args: Any) -> bool:
        args.clear()
        return True

    gateway = Gateway(
        [replace(OP, credential="alias", handler=handler)],
        [GRANT],
        audit=audit,
        approve=approve,
        resolve=resolve,
    )
    view = gateway.search("org", "reader")[0]
    assert view.credential is None
    with pytest.raises(ConnectError):
        view.handler(ARGS, None)
    registry = gateway.registry("org", "reader")
    assert registry is not gateway.registry("org", "reader")
    for value in ["a" * 1024, "β"]:
        args = {"key": value}
        assert registry.execute(OP.name, args).unwrap() == {"key": value}
    assert [c.args[1] for c in handler.call_args_list] == ["one", "two"]
    resolve.assert_called_with("org", "alias")
    calls = [event.args for event in audit.call_args_list]
    assert [c[:4] for c in calls] == [(*GRANT, "start"), (*GRANT, "success")] * 2
    first, second = calls[0][4], calls[2][4]
    assert first != second and UUID(first).version == UUID(second).version == 4
    assert [c[4] for c in calls] == [first, first, second, second]


@pytest.mark.parametrize("stage", ["start", "success"])
def test_audit_failure_closed_without_retry(stage: str) -> None:
    def audit(t: str, a: str, n: str, event: str, r: str) -> None:
        if event == stage:
            raise RuntimeError("private")

    handler = Mock(return_value=None)
    gateway = Gateway(
        [replace(OP, approval=False, handler=handler)], [GRANT], audit=audit
    )
    with pytest.raises(ConnectError, match="^audit_unavailable$") as error:
        gateway.call(*GRANT, ARGS)
    assert error.value.__context__ is None
    assert handler.call_count == int(stage == "success")


@pytest.mark.parametrize(
    "output",
    [
        float("nan"),
        object(),
        "x" * 65535,
        {"nested": ["a\nβ"]},
        {"a\nβ": 1},
        ConnectError("private"),
    ],
)
def test_bad_results_and_exceptions_are_contained(output: Any) -> None:
    audit = Mock(return_value=None)
    handler = Mock(side_effect=[output])
    gateway = Gateway(
        [replace(OP, approval=False, handler=handler, credential="alias")],
        [GRANT],
        audit=audit,
        resolve=lambda *_: "a\nβ",
    )
    with pytest.raises(ConnectError, match="^failed$") as error:
        gateway.call(*GRANT, ARGS)
    assert error.value.__context__ is None
    assert audit.call_args.args[:4] == (*GRANT, "failed")


@pytest.mark.parametrize(
    "resolver", [None, Mock(return_value=""), Mock(side_effect=ValueError("private"))]
)
def test_credential_failure_no_dispatch(resolver: Any) -> None:
    handler = Mock()
    gateway = Gateway(
        [replace(OP, approval=False, handler=handler, credential="alias")],
        [GRANT],
        audit=Mock(return_value=None),
        resolve=resolver,
    )
    with pytest.raises(ConnectError, match="^failed$"):
        gateway.call(*GRANT, ARGS)
    handler.assert_not_called()


@pytest.mark.parametrize("sink", [Mock(return_value=False), AsyncMock()])
def test_audit_explicit_failure_before_approval(sink: Any) -> None:
    approve = Mock(return_value=True)
    gateway = Gateway([OP], [GRANT], audit=sink, approve=approve)
    with pytest.raises(ConnectError, match="audit_unavailable"):
        gateway.call(*GRANT, ARGS)
    approve.assert_not_called()


def test_bounded_result_snapshot() -> None:
    value = ["β" * 32766]
    gateway = Gateway(
        [replace(OP, approval=False, handler=lambda *_: value)],
        [GRANT],
        audit=Mock(return_value=None),
    )
    snapshot = gateway.call(*GRANT, ARGS)
    assert snapshot == value
    value.append("x")
    assert len(snapshot) == 1
    with pytest.raises(ConnectError, match="failed"):
        gateway.call(*GRANT, ARGS)


@pytest.mark.parametrize("bad", [{"self": "x"}, {"cancellation": "x"}, {1: "x"}, None])
async def test_registry_rejects_unsafe_expansion(bad: Any) -> None:
    audit = Mock(return_value=None)
    registry = Gateway([OP], [GRANT], audit=audit).registry("org", "reader")
    assert registry.execute(OP.name, bad).is_err()
    assert (await registry.execute_async(OP.name, bad)).is_err()
    audit.assert_not_called()


async def _async_events() -> Any:
    yield "unwritten"


@pytest.mark.parametrize(
    "sink",
    [
        lambda *_: 0,
        lambda *_: iter(()),
        lambda *_: _async_events(),
        lambda *_: (x for x in ("unwritten",)),
    ],
)
def test_non_acknowledging_audit_stops_dispatch(sink: Any) -> None:
    handler = Mock()
    gateway = Gateway(
        [replace(OP, handler=handler, approval=False)], [GRANT], audit=sink
    )
    with pytest.raises(ConnectError, match="audit_unavailable"):
        gateway.call(*GRANT, ARGS)
    handler.assert_not_called()
