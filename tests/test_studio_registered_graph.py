"""Exercise registered Studio HTTP requests across real process boundaries."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import tempfile
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import Any, Iterator
from unittest.mock import Mock

import pytest

from maple.durable import Database, DurableError
from tests.studio_graph_runtime_lab import _approve, _invoice, _start
from tests.test_management_studio import request
from tools._studio_data import StudioData
from tools._studio_graph_runtime import _status, attach
from tools.management_studio import StudioServer

_ROUTE = "/api/graph-runtime"
_Row = dict[str, Any]
_Lab = tuple[dict[str, StudioServer], Database]
_RUN = dict(capability="invoice@r1", runId="invoice-01")


@pytest.fixture(scope="module")
def lab() -> Iterator[_Lab]:
    if (
        importlib.util.find_spec("pg8000") is None
        or not shutil.which("initdb")
        or not shutil.which("pg_ctl")
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("private local PostgreSQL tools required")
    with tempfile.TemporaryDirectory(prefix="gr-") as tmp, ExitStack() as stack:
        yield _start(Path(tmp), stack)


def _post(server: StudioServer, **body: Any) -> _Row:
    status, raw = request(server, _ROUTE, json.dumps(body).encode())
    assert status == 200, (status, raw)
    return dict(json.loads(raw))


def _wait(server: StudioServer, state: str, **run: str) -> _Row:
    deadline = monotonic() + 10
    while True:
        result = _post(server, op="status", **run)
        if result["state"] == state:
            return result
        assert monotonic() < deadline, result
        sleep(0.05)


def test_auth_and_fixed_scope(lab: _Lab, monkeypatch: pytest.MonkeyPatch) -> None:
    servers, db = lab
    author = servers["author"]
    reviewer = servers["reviewer"]
    assert json.loads(request(author, "/api/snapshot")[1])["graphRuntime"]
    assert request(author, _ROUTE, Authorization="Bearer invalid")[0] == 403
    assert request(author, _ROUTE, b"{}", **{"X-Maple-Project": "other"})[0] == 403
    catalog = _post(author, op="catalog")
    assert catalog["canSubmit"] and not _post(reviewer, op="catalog")["canSubmit"]
    (item,) = catalog["deployments"]
    assert item["inputs"] == {"amount": "integer"}
    assert set(item["graph"]) == {"name", "entry", "nodes"}
    assert "threshold" not in json.dumps(item)
    denied = dict(_RUN, runId="denied")
    submit = dict(op="submit", **denied, inputs={"amount": 5})
    raw = json.dumps(submit).encode()
    assert request(reviewer, _ROUTE, raw)[0] == 403
    for invalid in (
        dict(submit, workspace="other"),
        dict(submit, inputs={"amount": True}),
        dict(submit, capability=[]),
        dict(submit, runId="/invalid"),
        dict(submit, op="approve"),
    ):
        assert "error" in _post(author, **invalid)
    identity = Mock()
    identity.authorize.return_value = "read"
    monkeypatch.setattr(author, "identity", identity)
    assert request(author, _ROUTE, raw)[0] == 403
    assert not _post(author, op="catalog")["canSubmit"]
    assert "error" in _post(author, op="status", **denied)
    monkeypatch.setattr(author, "projects", Mock())
    assert request(author, _ROUTE, raw)[0] == 403
    source = author.data
    assert isinstance(source, StudioData)
    monkeypatch.delattr(source, "graph_runtime")
    monkeypatch.setattr(author, "projects", None)
    assert request(author, _ROUTE, raw)[0] == 403
    assert "graphRuntime" not in json.loads(request(author, "/api/snapshot")[1])
    with pytest.raises(PermissionError):
        attach(source, db, [_invoice()])
    with pytest.raises(PermissionError):
        attach(source, replace(db, user="graph_reviewer"), [_invoice()])
    with pytest.raises(ValueError):
        attach(source, db, [_invoice("foreign")])
    with pytest.raises(ValueError):
        attach(source, replace(db, database="elsewhere"), [_invoice()])


def test_guarded_progress_and_redaction(lab: _Lab) -> None:
    servers, db = lab
    author, reviewer = servers["author"], servers["reviewer"]
    submit = dict(op="submit", **_RUN, inputs={"amount": 12345678})
    assert _post(author, **submit)["runId"] == _RUN["runId"]
    waiting = _wait(reviewer, "awaiting_approval", **_RUN)
    assert waiting["next"] == "release" and waiting["completed"] == ["prepare"]
    assert waiting == _post(author, **submit)
    assert "error" in _post(author, **dict(submit, inputs={"amount": 1}))
    assert "error" in _post(reviewer, op="approve", **_RUN)
    assert _post(author, op="status", **_RUN) == waiting
    observer = replace(db, user="graph_reviewer")
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _invoice().plan.status(observer, _RUN["runId"])
    with pytest.raises(DurableError, match="FORBIDDEN"):
        _invoice().plan.approve(observer, _RUN["runId"], "guess")
    _approve(db, _RUN["runId"])
    result = _wait(author, "completed", **_RUN)
    assert result["completed"] == ["prepare", "release"] and result["next"] is None
    assert result["active"] and result["generation"] > waiting["generation"]
    for reply in (result, waiting):
        assert set(reply) == {
            "runId",
            "capability",
            "state",
            "generation",
            "next",
            "completed",
            "events",
            "active",
        }
        assert reply["events"]
        for event in reply["events"]:
            assert set(event) == {"seq", "event", "generation", "recorded"}
        for private in ("lab-private", "12345678", "graph_worker", "graph_approver"):
            assert private not in json.dumps(reply)
    run = dict(_RUN, runId="invoice-02")
    _post(author, op="submit", inputs={"amount": 9999}, **run)
    done = _wait(reviewer, "completed", **run)
    assert "awaiting_approval" not in json.dumps(done)


@pytest.mark.parametrize("state", ["needs_reconciliation", "resolved", "completed"])
def test_closed_or_uncertain_run_has_no_next_action(state: str) -> None:
    row = dict(
        state=state,
        generation=3,
        active=True,
        checkpoint=dict(next_node="release", completed_nodes=["prepare"]),
        events=[],
    )
    status = _status(_invoice(), row, "closed")
    assert status["next"] is None
    assert status["completed"] == ["prepare"]
