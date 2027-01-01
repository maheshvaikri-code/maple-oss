"""Authenticated lab commands against real guarded threads and project agents."""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest

from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve
from tests.test_studio_fleet_http import _CONFIG, command
from tests.test_studio_graph_designer import _ROUTE, attach
from tests.test_studio_graph_engine import _child, _config, _parent
from tools import _studio_fleet_runtime as runtime
from tools import _studio_graph_threads as threads
from tools._studio_ecosystem import Lab
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private Studio lab")
_Row = dict[str, Any]


def _call(port: StudioServer, **body: Any) -> _Row:
    status, raw = request(port, _ROUTE, json.dumps(body).encode())
    assert status == 200, (status, raw)
    return dict(json.loads(raw))


def _start() -> _Row:
    config = _config()
    config["bindings"]["review"]["version"] = 1
    return dict(op="start", version=2, key=str(uuid4()), **config)


@pytest.fixture
def lab(tmp_path: Path) -> Lab:
    project = Lab(tmp_path, "org", "desk")
    for base, doc in enumerate((_child(7), _parent())):
        saved = project.graph_request(
            "org", "desk", "author", dict(op="save", base=base, document=doc)
        )
        assert saved["version"] == base + 1
    return project


def test_scope_roles_and_recovery(lab: Lab, tmp_path: Path) -> None:
    other = tmp_path / "other"
    other.mkdir(mode=0o700)
    start = _start()
    with serve(lab) as port, serve(lab, "reviewer") as reviewer:
        assert request(port, _ROUTE, json.dumps(start).encode())[0] == 403
        attach(port, lab)
        attach(reviewer, lab)
        for op in ("start", "branch", "advance"):
            assert (
                request(reviewer, _ROUTE, json.dumps(dict(start, op=op)).encode())[0]
                == 403
            )
        first = _call(port, **start)
        assert first["state"] == {"amount": 10000}
        assert _call(port, **start) == first
        assert "error" in _call(port, **dict(start, inputs={"amount": 1}))
        assert _call(reviewer, op="threads")["threads"] == [first["thread"]]
        assert _call(port, op="save", base=2, document=_parent())["version"] == 3
        for cursor in range(1, 10):
            result = _call(port, op="advance", id=1, cursor=cursor, approve=False)
            if result["thread"]["status"] == "interrupted":
                break
        assert result["thread"]["status"] == "interrupted"
        assert result["thread"]["version"] == 2
        assert "error" in _call(
            port, op="branch", id=1, cursor=cursor + 1, at=cursor + 1, key=str(uuid4())
        )
    assert b"request_id" not in (tmp_path / "graph-threads.sqlite").read_bytes()
    separate = Lab(other, "org", "desk")
    assert (
        separate.graph_request("org", "desk", "author", dict(op="threads"))["threads"]
        == []
    )
    restored = Lab(tmp_path, "org", "desk")
    with serve(restored) as port, serve(restored, "reviewer") as reviewer:
        attach(port, restored)
        attach(reviewer, restored)
        assert _call(port, op="thread", id=1)["events"] == result["events"]
        for approve in (True, False):
            result = _call(
                port,
                op="advance",
                id=1,
                cursor=result["thread"]["cursor"],
                approve=approve,
            )
        assert result["thread"]["status"] == "completed"
        assert result["state"]["route"] == "PRIVATE"
        visible = _call(reviewer, op="thread", id=1)
        assert visible["state"] == {} and visible["events"] == result["events"]
        assert "PRIVATE" not in json.dumps(visible)


def test_concurrent_cursor_branch_and_budget(lab: Lab) -> None:
    with serve(lab) as port:
        attach(port, lab)
        start = _start()
        lab.project_meter(3, True)
        assert "error" in _call(port, **start)
        lab.project_meter(3, False)
        assert _call(port, **start)["limits"]["used"] == 1
        advance = dict(op="advance", id=1, cursor=1, approve=False)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: _call(port, **advance), range(2)))
        assert sum("error" in row for row in results) == 1
        assert all(row["limits"]["used"] == 2 for row in results)
        branch = dict(op="branch", id=1, cursor=2, at=2, key=str(uuid4()))
        copy = _call(port, **branch)
        assert copy["limits"]["used"] == 3
        assert copy["thread"]["parent"] == 1 and copy["thread"]["cursor"] == 1
        assert len(copy["events"]) == 1 and copy["events"][0]["step"] == 1
        marker = copy["events"][0]
        assert marker["calls"] == ["Restored thread 1 · checkpoint 2"]
        assert marker["nodes"] == marker["edges"] == marker["writes"] == []
        assert _call(port, **branch) == copy
        assert "error" in _call(port, **dict(advance, cursor=2))
        lab.project_meter(10, False)
        resumed = _call(port, **dict(advance, id=2))
        assert resumed["events"][-1]["calls"]
        assert _call(port, op="thread", id=1)["thread"]["cursor"] == 2


def test_pinned_active_agent_only(lab: Lab) -> None:
    def fleet(body: bytes) -> None:
        lab.fleet_request("org", "desk", "author", json.loads(body))

    fleet(command("create", 0, **_CONFIG))
    with serve(lab) as port, serve(lab, "reviewer") as reader:
        attach(port, lab)
        attach(reader, lab)
        assert _call(reader, op="threads")["agents"] == []
        assert _call(port, op="threads")["agents"] == [
            dict(id="agent-1", version=1, name="Desk")
        ]
        start = _start()
        start["bindings"]["review"] = dict(
            kind="agent", id="agent-1", version=1, topic="access"
        )
        assert _call(port, **start)["thread"]["cursor"] == 1
        fleet(command("save", 1, "agent-1", **dict(_CONFIG, prompt="New {topic}")))
        assert (
            _call(port, op="advance", id=1, cursor=1, approve=False)["thread"]["cursor"]
            == 2
        )
        fleet(command("archive", 2, "agent-1"))
        step = dict(op="advance", id=1, cursor=2, approve=False)
        assert "error" in _call(port, **step)
        assert "error" in _call(
            port, op="branch", id=1, cursor=2, at=1, key=str(uuid4())
        )
        fleet(command("unarchive", 3, "agent-1"))
        result = _call(port, **step)
        answer = runtime.execute(_CONFIG, "access", [])["output"]
        assert result["state"]["route"] == answer
        assert result["limits"]["used"] == 3
        assert answer not in json.dumps(_call(reader, op="thread", id=1))


def test_invalid_and_full_history_never_execute(
    lab: Lab, monkeypatch: pytest.MonkeyPatch
) -> None:
    start = _start()
    with serve(lab) as port:
        attach(port, lab)
        for changes in (
            dict(key="bad"),
            dict(version=True),
            dict(role="author"),
            dict(version=3),
            dict(bindings={"review": dict(kind="graph", version=2, outputs={})}),
        ):
            assert "error" in _call(port, **dict(start, **changes))
        assert _call(port, op="threads")["threads"] == []
        assert _call(port, **start)["limits"]["used"] == 1
        monkeypatch.setattr(
            threads.engine,
            "step",
            lambda *a: pytest.fail("dispatched before admission"),
        )
        for bound in ("_MAX_THREADS", "_MAX_EVENTS", "_MAX_CURSOR", "_MAX_BYTES"):
            with monkeypatch.context() as patch:
                patch.setattr(threads, bound, 1)
                body = (
                    dict(start, key=str(uuid4()))
                    if bound == "_MAX_THREADS"
                    else dict(op="advance", id=1, cursor=1, approve=False)
                )
                assert "error" in _call(port, **body)
        assert _call(port, op="threads")["limits"]["used"] == 1


def test_reviewer_does_not_create_history(tmp_path: Path) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab, "reviewer") as reader:
        attach(reader, lab)
        assert _call(reader, op="threads")["threads"] == []
        assert "error" in _call(reader, op="thread", id=1)
        assert not list(tmp_path.glob("graph-*.sqlite"))
