"""Private credential rotation, reservations and single-attempt failure handling."""

from __future__ import annotations

import json
import os
import secrets
from pathlib import Path
from threading import Event
from typing import Mapping
from unittest.mock import Mock, patch

import pytest

from maple.autonomy.workflow import NodeHandler, WorkflowContext
from tools._production_provider import Admission
from tools.production_agent import manifest, run

pytestmark = pytest.mark.skipif(os.name != "posix", reason="POSIX private files")


@pytest.fixture
def credential(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("MAPLE_MODEL_KEY", secrets.token_hex(16))
    monkeypatch.delenv("MAPLE_MODEL_DAILY_MICROUSD", raising=False)
    monkeypatch.delenv("MAPLE_MODEL_ATTEMPT_MICROUSD", raising=False)
    path = tmp_path / "credential"
    path.touch(mode=0o600)
    path.write_text(secrets.token_hex(16) + "\n")
    monkeypatch.setenv("MAPLE_MODEL_KEY_FILE", str(path))
    return path


@pytest.mark.parametrize("value", ["", "a\nb", "a b", "é", "x" * 4097])
def test_invalid_file_never_falls_back(credential: Path, value: str) -> None:
    credential.write_text(value)
    with pytest.raises(ValueError):
        Admission(credential.parent, "tenant", Event())


def test_recheck_at_dispatch(credential: Path) -> None:
    gate = Admission(credential.parent, "tenant", Event())
    request = Mock(headers={})
    credential.chmod(0o644)
    with pytest.raises(ValueError):
        gate.authorize(request)
    credential.chmod(0o600)
    target = credential.rename(credential.with_suffix(".new"))
    with pytest.raises(OSError):
        gate.authorize(request)
    credential.symlink_to(target)
    with pytest.raises(OSError):
        gate.authorize(request)
    assert request.headers == {}


@pytest.mark.parametrize("limit,cost", [("", "1"), ("2", "0"), ("1", "2"), ("1", "")])
def test_budget_config(
    credential: Path, monkeypatch: pytest.MonkeyPatch, limit: str, cost: str
) -> None:
    if limit:
        monkeypatch.setenv("MAPLE_MODEL_DAILY_MICROUSD", limit)
    if cost:
        monkeypatch.setenv("MAPLE_MODEL_ATTEMPT_MICROUSD", cost)
    with pytest.raises(ValueError):
        Admission(credential.parent, "tenant", Event())


def test_shared_budget(credential: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("MAPLE_MODEL_DAILY_MICROUSD", "10")
    monkeypatch.setenv("MAPLE_MODEL_ATTEMPT_MICROUSD", "6")
    monkeypatch.setattr("maple.operations.quota.time", lambda: 86401)
    gate = Admission(credential.parent, "tenant", Event())
    gate.authorize(Mock(headers={}))
    other = Admission(credential.parent, "tenant", Event())
    denied = Mock(headers={})
    with pytest.raises(ValueError):
        other.authorize(denied)
    assert denied.headers == {}
    assert other.is_set()


def test_rotation_cooldown_and_revocation(
    credential: Path, caplog: pytest.LogCaptureFixture
) -> None:
    pytest.importorskip("openai")
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    initial = credential.read_text().strip()
    rotated = secrets.token_hex(16)
    calls: list[bool] = []

    class Model(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            expect = rotated if calls else initial
            calls.append(self.headers["Authorization"] == f"Bearer {expect}")
            self.send_response(503)
            self.end_headers()

    root = credential.parent
    path = root / "release"
    path.touch(mode=0o600)
    stop = Event()
    with HTTPServer(("127.0.0.1", 0), Model) as server:
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        path.write_text(json.dumps(manifest("tenant", "project", "v1", endpoint, "m")))
        thread = Thread(target=server.serve_forever, args=(0.05,))
        thread.start()
        try:
            with (
                patch("tools.production_agent.Database.from_env"),
                patch("tools.production_agent.worker") as worker,
                patch.object(stop, "wait", side_effect=[False, False, True]) as wait,
            ):

                def poll(
                    db: object,
                    item: object,
                    agent_id: str,
                    handlers: Mapping[str, NodeHandler],
                    gate: Admission,
                    **kwargs: object,
                ) -> None:
                    assert not gate.is_set()
                    attempt = worker.call_count
                    ctx = WorkflowContext(
                        {"question": "hello"},
                        f"r{attempt}",
                        "respond",
                        execution_key=str(attempt),
                    )
                    if attempt == 2:
                        new = root / "next"
                        new.touch(mode=0o600)
                        new.write_text(rotated)
                        new.replace(credential)
                    if attempt == 3:
                        credential.rename(root / "revoked")
                    with pytest.raises(ValueError, match="Service effect unavailable"):
                        handlers["respond"](ctx)
                    assert gate.is_set()
                    with pytest.raises(ValueError):
                        gate.authorize(Mock(headers={}))
                    assert len(calls) == min(attempt, 2)

                worker.side_effect = poll
                run(path, "answer@v1", endpoint, "m", root, "runner", 10240, stop)
                assert [item.args for item in wait.call_args_list] == [(30,)] * 3
                assert calls == [True, True]
                assert initial not in caplog.text and rotated not in caplog.text
        finally:
            server.shutdown()
            thread.join()
