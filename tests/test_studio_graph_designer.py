"""Authenticated Studio graph versions, guarded fixtures and scoped metering."""

from __future__ import annotations

import http.client
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast
from unittest.mock import Mock

import pytest

from tests.test_management_studio import request
from tests.test_studio_ecosystem import serve
from tools._studio_ecosystem import Lab
from tools.management_studio import StudioServer

pytestmark = pytest.mark.skipif(os.name != "posix", reason="private Studio lab")
_ROUTE = "/api/graph-designer"
_Row = dict[str, Any]


@pytest.fixture
def graph() -> _Row:
    return dict(
        graph=dict(
            version=1,
            name="order",
            entry="send",
            nodes={"send": {"next": "__end__"}},
            state={"note": "string"},
            inputs=["note"],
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
                    target="send",
                    effect="require_approval",
                )
            ],
        ),
        effects=["send"],
        positions={},
    )


def simulate() -> _Row:
    return dict(
        op="simulate",
        version=1,
        inputs={"note": "PRIVATE_FIXTURE"},
        outputs={},
        approve=True,
        fault=None,
    )


def call(port: StudioServer, **body: Any) -> _Row:
    status, raw = request(port, _ROUTE, json.dumps(body).encode())
    assert status == 200, (status, raw)
    assert b"PRIVATE_FIXTURE" not in raw
    return dict(json.loads(raw))


def attach(port: StudioServer, lab: Lab) -> None:
    source = cast(Mock, port.data)
    source._distributed = None
    source.snapshot.return_value = {}
    source.lab_graph = lab.graph_request
    assert json.loads(request(port, "/api/snapshot")[1])["labGraph"] is True


def test_opt_in_graph_port_and_exact_assets(tmp_path: Path) -> None:
    with serve(Lab(tmp_path, "org", "desk")) as port:
        cast(Mock, port.data)._distributed = None
        cast(Mock, port.data).snapshot.return_value = {}
        assert request(port, "/api/snapshot") == (200, b"{}")
        assert request(port, _ROUTE, b'{"op":"list"}')[0] == 403
        for url, status in (
            ("/graph-designer.js", 200),
            ("/graph-designer.css", 200),
            ("/graph-compose.js", 200),
            ("/designer/app.js", 200),
            ("/designer/canvas.js", 200),
            ("/designer/canvas.css", 200),
            ("/designer/style.css", 200),
            ("/designer/index.html", 404),
            ("/designer/../studio.py", 404),
        ):
            conn = http.client.HTTPConnection("127.0.0.1", port.server_port, timeout=3)
            conn.request("GET", url)
            reply = conn.getresponse()
            assert reply.status == status
            assert port.token.encode() not in reply.read()
            assert reply.getheader("Cache-Control") == "no-store"
            conn.close()


def test_graph_rejects_oversized_length_before_body(tmp_path: Path) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as author:
        attach(author, lab)
        limit = 512 * 1024
        body = b'{"op":"list"}'.ljust(limit)
        assert request(author, _ROUTE, body)[0] == 200
        # Wait for rejection at the headers so an early close cannot race sendall.
        headers = {"Content-Length": str(limit + 1)}
        assert request(author, _ROUTE, b"", **headers) == (400, b"{}")
        oversized = b'{"op":"list"}' + b" " * limit
        assert request(
            author, _ROUTE, b"", **{"Content-Length": str(len(oversized))}
        ) == (400, b"{}")


def test_graph_admission_and_isolation(tmp_path: Path, graph: _Row) -> None:
    for folder in ("first", "second"):
        (tmp_path / folder).mkdir(mode=0o700)
    lab = Lab(tmp_path / "first", "org", "desk")
    other = Lab(tmp_path / "second", "org", "desk")
    with serve(lab) as author, serve(lab, "reviewer") as reviewer, serve(
        other
    ) as separate:
        for port in (author, reviewer, separate):
            attach(port, other if port is separate else lab)
        for op in ("validate", "save", "simulate"):
            assert (
                request(
                    reviewer, _ROUTE, json.dumps(dict(op=op, role="author")).encode()
                )[0]
                == 403
            )
        for headers in (
            {"Origin": "null"},
            {"Authorization": "Bearer " + reviewer.token},
        ):
            assert request(author, _ROUTE, b'{"op":"list"}', **headers)[0] == 403
        assert (
            request(author, _ROUTE, b'{"op":"save","document":{"a":1,"a":2}}')[0] == 400
        )
        assert (
            request(author, _ROUTE, b'{"op":"get","version":9007199254740992}')[0]
            == 422
        )
        with pytest.raises(PermissionError):
            lab.graph_request("other", "desk", "author", dict(op="list"))
        assert call(reviewer, op="list")["role"] == "auditor"
        assert call(author, op="list")["role"] == "editor"
        assert "error" in call(author, op="save", base=0, document={})
        assert call(author, op="validate", document=graph)["valid"]
        assert call(author, op="save", base=0, document=graph)["version"] == 1
        assert "newer" in call(author, op="save", base=0, document=graph)["error"]
        assert call(separate, op="list")["versions"] == []
        assert call(reviewer, op="get", version=1)["document"] == graph
        graph["policy"]["rules"][0]["effect"] = "deny"
        assert call(author, op="save", base=1, document=graph)["version"] == 2
        assert (
            call(reviewer, op="diff", left=1, right=2)["changes"][0]["after"] == "deny"
        )
        first = call(author, **simulate())
        assert first["approvals"] == 1 and first["limits"]["used"] == 1
        assert call(author, **dict(simulate(), version=2))["blocked"] == ["node.enter"]
        assert call(reviewer, op="run", id=1)["approvals"] == 1
        assert call(separate, op="list")["runs"] == []
        assert lab.request("org", "desk", "author", {})["settings"]["used"] == 2


def test_paused_exhausted_and_concurrent_simulation(
    tmp_path: Path, graph: _Row
) -> None:
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as port:
        attach(port, lab)
        lab.project_meter(1, True)
        assert call(port, op="save", base=0, document=graph)["limits"]["paused"]
        assert "error" in call(port, **simulate())
        assert call(port, op="list")["runs"] == []
        lab.project_meter(1, False)
        with ThreadPoolExecutor(2) as pool:
            responses = list(pool.map(lambda _: call(port, **simulate()), range(2)))
        assert sum("id" in r for r in responses) == 1
        assert sum("error" in r for r in responses) == 1
        summary = call(port, op="list")
        assert len(summary["runs"]) == summary["limits"]["used"] == 1


def test_failed_report_storage_cannot_reclaim_work(
    tmp_path: Path, graph: _Row, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maple.designer.studio import Studio

    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as port:
        attach(port, lab)
        lab.project_meter(1, False)
        assert call(port, op="save", base=0, document=graph)["version"] == 1
        with monkeypatch.context() as patch:
            lost = Mock(side_effect=OSError("PRIVATE_FAILURE"))
            patch.setattr(Studio, "request", lost)
            assert request(port, _ROUTE, json.dumps(simulate()).encode()) == (
                503,
                b"{}",
            )
            assert "error" in call(port, **simulate())
            lost.assert_called_once()
        state = call(port, op="list")
        assert state["runs"] == []
        assert state["limits"]["used"] == 1


def test_project_listener_requires_explicit_authorized_environment(
    tmp_path: Path, graph: _Row
) -> None:
    from contextlib import ExitStack

    from tools._studio_project_router import Router
    from tools._studio_projects import Projects

    with ExitStack() as stack:
        directory = Projects(tmp_path / "catalog", lab=True, org="org", name="desk")
        stack.callback(directory.close)

        def unexpected(*args: str) -> Any:
            pytest.fail("A designer request must not provision another source")

        router = Router(directory, unexpected)
        lab = Lab(tmp_path, "org", "desk")
        author = stack.enter_context(serve(lab))
        reviewer = stack.enter_context(serve(lab, "reviewer"))
        for port in (author, reviewer):
            attach(port, lab)
            router.attach(port)
        save = json.dumps(dict(op="save", base=0, document=graph)).encode()
        query = b'{"op":"list"}'
        header = "X-Maple-Project"
        initial = directory.default
        stage = directory.resolve("org", "desk", "staging")
        assert request(author, _ROUTE, save)[0] == 403
        assert request(reviewer, _ROUTE, query)[0] == 403
        assert request(author, _ROUTE, save, **{header: stage})[0] == 403
        assert request(reviewer, _ROUTE, save, **{header: initial})[0] == 403
        assert request(author, _ROUTE, save, **{header: initial})[0] == 200
        status, raw = request(reviewer, _ROUTE, query, **{header: initial})
        assert status == 200 and json.loads(raw)["versions"] == [
            dict(id=1, name="order")
        ]


def test_studio_committed_checkpoints_are_private_and_pinned(
    tmp_path: Path, graph: _Row
) -> None:
    from maple.designer.studio import Studio

    lab = Lab(tmp_path, "org", "desk")
    graph["graph"]["state"]["flag"] = "boolean"
    graph["graph"]["nodes"]["send"]["writes"] = ["flag"]
    replay = dict(simulate(), outputs={"send": {"flag": True}})
    with serve(lab) as author, serve(lab, "reviewer") as reader:
        attach(author, lab)
        attach(reader, lab)
        call(author, op="save", base=0, document=graph)
        paused = call(author, **dict(replay, approve=False))
        assert [r["status"] for r in paused["checkpoints"]] == [
            "running",
            "interrupted",
        ]
        result = call(author, **replay)
        rows = result["checkpoints"]
        assert [r["status"] for r in rows] == [
            "running",
            "interrupted",
            "running",
            "completed",
        ]
        assert all(
            r["step"] == 0
            and r["next"] == "send"
            and not r["writes"]
            and not r["edges"]
            for r in rows[:-1]
        )
        assert rows[-1] == dict(
            step=1,
            status="completed",
            next=None,
            edges=["send:__end__"],
            writes=["flag"],
        )
        assert result["checkpointsTruncated"] is False
        graph["policy"]["rules"][0]["effect"] = "deny"
        assert call(author, op="save", base=1, document=graph)["version"] == 2
        denied = call(author, **dict(replay, version=2))
        assert all(not r["writes"] and not r["edges"] for r in denied["checkpoints"])
        pinned = call(reader, op="run", id=result["id"])
        assert pinned["version"] == 1 and pinned["checkpoints"] == rows
        assert (
            b"PRIVATE_FIXTURE" not in (tmp_path / "graph-designer.sqlite").read_bytes()
        )
    separate = Studio(tmp_path / "standalone.sqlite")
    separate.request("editor", dict(op="save", base=0, document=graph))
    ordinary = separate.request("editor", replay)
    assert "checkpoints" not in ordinary and "checkpointsTruncated" not in ordinary


@pytest.mark.parametrize(
    "bound,expected", [("_MAX_TRACE_ROWS", 1), ("_MAX_TRACE_BYTES", 0)]
)
def test_checkpoint_limits(
    tmp_path: Path,
    graph: _Row,
    monkeypatch: pytest.MonkeyPatch,
    bound: str,
    expected: int,
) -> None:
    from maple.harness import guardrails

    monkeypatch.setattr(guardrails, bound, 1)
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as port:
        attach(port, lab)
        call(port, op="save", base=0, document=graph)
        result = call(port, **simulate())
        assert result["checkpointsTruncated"] is True
        assert len(result["checkpoints"]) == expected
        assert result["covered"] == ["send:__end__"]


def test_trace_joins_only_committed_fork_writes(tmp_path: Path, graph: _Row) -> None:
    lab = Lab(tmp_path, "org", "desk")
    spec = graph["graph"]
    spec["entry"] = "start"
    spec["state"].update(a="string", b="string")
    spec["nodes"].update(
        start=dict(fork=["first", "second"], join="send"),
        first=dict(writes=["a"]),
        second=dict(writes=["b"]),
    )
    replay = dict(
        simulate(),
        outputs={"first": {"a": "PRIVATE_FIXTURE"}, "second": {"b": "PRIVATE_FIXTURE"}},
    )
    with serve(lab) as port:
        attach(port, lab)
        assert call(port, op="save", base=0, document=graph)["version"] == 1
        success = call(port, **replay)
        joined = next(row for row in success["checkpoints"] if row["writes"])
        assert joined["writes"] == ["a", "b"]
        assert joined["edges"] == [
            "first:send",
            "second:send",
            "start:first",
            "start:second",
        ]
        failed = call(port, **dict(replay, fault="node_error:second"))
        assert failed["status"] == "failed"
        assert all(not r["writes"] and not r["edges"] for r in failed["checkpoints"])


def test_store_conflict_omits_uncommitted_edge(
    tmp_path: Path, graph: _Row, monkeypatch: pytest.MonkeyPatch
) -> None:
    from maple.autonomy.workflow import InMemoryCheckpointStore

    save = InMemoryCheckpointStore.save

    def conflict(store: Any, checkpoint: Any, expected_version: Any = None) -> Any:
        return save(
            store, checkpoint, -1 if checkpoint.step_count else expected_version
        )

    monkeypatch.setattr(InMemoryCheckpointStore, "save", conflict)
    lab = Lab(tmp_path, "org", "desk")
    with serve(lab) as port:
        attach(port, lab)
        assert call(port, op="save", base=0, document=graph)["version"] == 1
        report = call(port, **simulate())
        assert report["status"] == "failed" and report["attempted"] == ["send:__end__"]
        assert report["covered"] == []
        assert [r["status"] for r in report["checkpoints"]] == [
            "running",
            "interrupted",
            "running",
        ]
