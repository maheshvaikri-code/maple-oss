"""Contract tests for the durable command group without database access."""

from __future__ import annotations

import json
import signal
import sys
from unittest.mock import MagicMock

import pytest

from maple.durable import cli

pytestmark = pytest.mark.skipif(
    sys.version_info < (3, 11), reason="Durable runtime requires Python 3.11+"
)
WORKSPACE = ["--workspace", "demo"]


@pytest.fixture
def runtime(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    runtime = MagicMock()
    for name in ("db", "client", "worker", "registry"):
        monkeypatch.setitem(
            sys.modules, f"maple.durable.{name}", getattr(runtime, name)
        )
    runtime.db.DurableError = RuntimeError
    return runtime


@pytest.mark.parametrize(
    "args",
    [
        ["status", "run"],
        WORKSPACE + ["approve", "run", "--reason", "ok", "--apply"],
        WORKSPACE + ["cancel", "run", "--revision", "2", "--apply"],
        WORKSPACE + ["resolve", "run", "--revision", "1", "--reason", "ok"],
        WORKSPACE + ["grant", "login", "worker", "--apply"],
        WORKSPACE + ["define", "echo", "1", "--steps", "[]", "--apply"],
        WORKSPACE + ["cancel", "run", "--revision", "-1", "--reason", "bad"],
        WORKSPACE + ["worker", "--agent-id", "a", "--handler", "sensitive"],
    ]
    + [
        WORKSPACE + ["submit", "--key", "k", "--payload", payload]
        for payload in ("sensitive", "NaN", "1e1000", "[" * 2000, "1" * 70000)
    ],
)
def test_invalid_input_rejected_before_db(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str], args: list[str]
) -> None:
    assert cli.main(args) == 2
    captured = capsys.readouterr()
    assert not captured.out
    assert "sensitive" not in captured.err
    assert json.loads(captured.err)["error"] == "INVALID_ARGUMENT"
    runtime.db.Database.from_env.assert_not_called()


def test_schema_commands(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str]
) -> None:
    db = runtime.db.Database.from_env.return_value
    db.call.return_value = {"version": 1}
    assert cli.main(["check"]) == 0
    assert json.loads(capsys.readouterr().out) == {"version": 1}
    db.call.assert_called_once_with("check_runtime")
    db.install.assert_not_called()
    assert cli.main(["install"]) == 0
    db.install.assert_called_once_with()


def test_grant_preview_and_apply(runtime: MagicMock) -> None:
    args = WORKSPACE + ["grant", "login", "worker", "--capability", "echo@1"]
    assert cli.main(args) == 0
    runtime.db.Database.from_env.assert_not_called()
    assert cli.main(args + ["--apply"]) == 0
    runtime.db.Database.from_env.return_value.grant.assert_called_once_with(
        "login", "demo", "worker", "echo@1"
    )


def test_define_requires_apply(runtime: MagicMock) -> None:
    steps = [[{"name": "echo", "policy": "pure", "approval": True}]]
    args = WORKSPACE + ["define", "echo", "1", "--steps", json.dumps(steps)]
    assert cli.main(args) == 0
    runtime.db.Database.from_env.assert_not_called()
    assert cli.main(args + ["--apply"]) == 0
    runtime.db.Database.from_env.return_value.define.assert_called_once_with(
        "demo", "echo", "1", steps
    )


def test_discover_empty(runtime: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:
    registry = runtime.registry.Registry.return_value
    registry.discover.return_value = []
    assert cli.main(WORKSPACE + ["discover", "echo@1"]) == 0
    registry.discover.assert_called_once_with("echo@1")
    assert json.loads(capsys.readouterr().out) == []


def test_submit_echo(runtime: MagicMock, capsys: pytest.CaptureFixture[str]) -> None:
    client = runtime.client.DurableClient.return_value
    client.submit.return_value = {"run_id": "r"}
    assert cli.main(WORKSPACE + ["submit", "--key", "k", "--payload", '{"x":1}']) == 0
    client.submit.assert_called_once_with(
        "k", "echo", "1", {"x": 1}, [[{"name": "echo", "policy": "pure"}]]
    )
    assert json.loads(capsys.readouterr().out) == {"run_id": "r"}


@pytest.mark.parametrize("verb", ["status", "history", "result", "inspect"])
def test_read_run(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str], verb: str
) -> None:
    client = runtime.client.DurableClient.return_value
    client.status.return_value = {"revision": 2}
    client.history.return_value = [{"event": "accepted"}]
    client.result.return_value = None
    assert cli.main(WORKSPACE + [verb, "r"]) == 0
    if verb == "inspect":
        expected = {
            "status": client.status.return_value,
            "history": client.history.return_value,
        }
        client.result.assert_not_called()
    else:
        getattr(client, verb).assert_called_once_with("r")
        expected = getattr(client, verb).return_value
    assert json.loads(capsys.readouterr().out) == expected


@pytest.mark.parametrize("verb", ["approve", "cancel", "revoke", "resolve"])
def test_guarded_mutation(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str], verb: str
) -> None:
    args = WORKSPACE + [verb, "r", "--revision", "2", "--reason", "reviewed"]
    if verb == "resolve":
        args += ["--output", '{"ok":true}']
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["applied"] is False
    runtime.db.Database.from_env.assert_not_called()
    mutation = getattr(runtime.client.DurableClient.return_value, verb)
    mutation.return_value = {"revision": 3}
    assert cli.main(args + ["--apply"]) == 0
    mutation.assert_called_once_with(
        "r", 2, "reviewed", *([{"ok": True}] if verb == "resolve" else [])
    )
    assert json.loads(capsys.readouterr().out) == {"revision": 3}


def test_runtime_error_no_details(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str]
) -> None:
    class Denied(RuntimeError):
        code = "FORBIDDEN"

    runtime.db.Database.from_env.side_effect = Denied("private detail")
    assert cli.main(["check"]) == 1
    captured = capsys.readouterr()
    assert not captured.out
    assert json.loads(captured.err) == {"error": "FORBIDDEN"}


@pytest.mark.parametrize("once", [True, False])
def test_worker_drains_after_current_claim(runtime: MagicMock, once: bool) -> None:
    original = signal.getsignal(signal.SIGTERM)
    factory = runtime.worker.DurableWorker
    context = factory.return_value
    worker = context.__enter__.return_value
    if not once:

        def stop() -> bool:
            handler = signal.getsignal(signal.SIGTERM)
            assert callable(handler)
            handler(signal.SIGTERM, None)
            return True

        worker.run_once.side_effect = stop
    assert cli.main(WORKSPACE + ["worker", "--agent-id", "a"] + ["--once"] * once) == 0
    assert factory.call_args.args[1:5] == ("demo", "a", "echo", "1")
    assert factory.call_args.args[5]["echo"]({"x": 1}, {}, "k") == {"x": 1}
    worker.run_once.assert_called_once_with()
    context.__exit__.assert_called_once_with(None, None, None)
    assert signal.getsignal(signal.SIGTERM) == original


def test_help_does_not_connect(
    runtime: MagicMock, capsys: pytest.CaptureFixture[str]
) -> None:
    assert cli.main(["--help"]) == 0
    assert "Python 3.11+" in capsys.readouterr().out
    assert cli.main(["define", "--help"]) == 0
    assert "--steps" in capsys.readouterr().out
    runtime.db.Database.from_env.assert_not_called()


def test_echo_matches_pinned_approval(runtime: MagicMock) -> None:
    client = runtime.client.DurableClient.return_value
    client.submit.return_value = {"run_id": "r"}
    args = ["submit", "--key", "k", "--payload", "{}", "--approval"]
    assert cli.main(WORKSPACE + args) == 0
    client.submit.assert_called_once_with(
        "k", "echo", "1", {}, [[{"name": "echo", "policy": "pure", "approval": True}]]
    )
