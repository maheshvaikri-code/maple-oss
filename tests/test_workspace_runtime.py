"""Exercise the durable profile through independent gateways and actual workers."""

from __future__ import annotations

import json
import os
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from http.client import HTTPConnection
from typing import Any
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest

from tests.test_workspace_team import call
from tests.workspace_runtime_lab import NODES, cluster, launch

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL lab required",
)
WORK = dict(
    threadId="private-thread",
    runId="private-run",
    question="What is the refund policy?",
    document="",
)


def test_stream_and_recover() -> None:
    __tracebackhide__ = True
    pytest.importorskip("pg8000")
    with cluster() as env, launch(env, initialize=True) as a, launch(
        env
    ) as b, ExitStack() as stack:
        red = a["tenants"]["red"]
        url = a["url"]
        other = b["tenants"]["red"]
        call(url, red["robin"], "/work-stream", WORK, (403,))
        call(url, red["alice"], "/work", dict(WORK, document="not permitted"), (400,))
        call(url, red["alice"], "/work", dict(WORK, question="/mcp book"), (400,))
        for node in NODES[:2]:
            stack.enter_context(launch(env, node))
        conn = HTTPConnection("127.0.0.1", urlsplit(url).port, timeout=12)
        stack.callback(conn.close)
        conn.request(
            "POST",
            "/work-stream",
            json.dumps(WORK),
            {
                "Content-Type": "application/json",
                "Origin": url,
                "Authorization": "Bearer " + red["alice"],
            },
        )
        response = conn.getresponse()
        assert response.status == 200
        assert response.getheader("Content-Type", "").startswith("text/event-stream")
        events: list[dict[str, Any]] = []
        while True:
            line = response.readline()
            assert line.startswith(b"data:") and response.readline() == b"\n"
            event = json.loads(line[5:])
            if event["type"] == "complete":
                break
            assert set(event) == {"type", "kind", "stage", "revision", "attempt"}
            assert event["type"] == "progress"
            assert event["revision"] > len(events)
            assert "private" not in line.decode() and "refund" not in line.decode()
            events.append(event)
            if event["kind"] == "completed" and event["stage"] == "researcher":
                assert not call(b["url"], other["bob"], "/state", {})["items"]
                assert (
                    call(b["url"], other["alice"], "/state", {})["runtime"]["pending"]
                    == WORK
                )
                assert (
                    call(b["url"], other["bob"], "/state", {})["runtime"]["pending"]
                    is None
                )
                assert (
                    call(b["url"], other["robin"], "/state", {})["runtime"]["pending"]
                    is None
                )
                call(b["url"], other["bob"], "/work", WORK, (409,))
                stack.enter_context(launch(env, "evaluator"))
        assert [e["stage"] for e in events if e["kind"] == "completed"] == list(NODES)
        saved = call(b["url"], other["alice"], "/work", WORK)
        assert "30 days" in saved["items"][0]["draft"]
        assert not saved["runtime"]["pending"]
        call(
            b["url"], other["alice"], "/work", dict(WORK, question="different"), (409,)
        )
        call(b["url"], other["bob"], "/work", WORK, (409,))
        assert not call(b["url"], b["tenants"]["blue"]["alice"], "/state", {})["items"]
        follow = dict(
            WORK, runId="second", parentRunId=WORK["runId"], question="How long?"
        )
        item = call(url, red["alice"], "/work", follow)["items"][0]
        assert item["revision"] == 2 and "30 days" in item["draft"]
        decision = dict(
            threadId=WORK["threadId"], revision=2, action="submit", draft=item["draft"]
        )
        call(url, red["alice"], "/decision", decision)
        approve = dict(threadId=WORK["threadId"], revision=3, action="approve")
        receipt = call(b["url"], other["robin"], "/decision", approve)["items"][0][
            "receipt"
        ]
        assert receipt
        call(url, red["robin"], "/decision", approve, (409,))
        studio = red["studio"]
        assert (
            call(studio["url"], studio["key"], "/api/snapshot", {})["summary"]["count"]
            == 4
        )


def test_recover_pending_on_new_gateway() -> None:
    pytest.importorskip("pg8000")
    from tools import _workspace_engine as engine
    from tools._workspace_enterprise import Enterprise
    from tools._workspace_state import Conflict

    with cluster() as env, patch.dict(
        os.environ, env, clear=True
    ), ExitStack() as stack:
        team = Enterprise.open_lab(True, None, runtime=True)
        team.bind("synthetic-keys")
        drive = engine.drive

        def interrupted(*args: Any, **kwargs: Any) -> Any:
            return drive(*args, **kwargs, timeout=0.1)

        with patch.object(engine, "drive", interrupted), pytest.raises(TimeoutError):
            team.work("red", "alice", WORK)
        restarted = Enterprise.open_lab(False, None, runtime=True)
        restarted.bind("synthetic-keys")
        with pytest.raises(Conflict):
            restarted.work("red", "alice", dict(WORK, question="new"))
        for node in NODES:
            stack.enter_context(launch(env, node))
        assert restarted.work("red", "alice", WORK)["items"][0]["revision"] == 1
        assert len(team.store.report("red")) == 1


@pytest.mark.parametrize("bad", [False, True])
def test_simulated_model_policy(monkeypatch: pytest.MonkeyPatch, bad: bool) -> None:
    pytest.importorskip("pg8000")
    from time import monotonic, sleep

    from tools import _workspace_answer
    from tools._workspace_engine import Uncertain, worker
    from tools._workspace_enterprise import AgentReport, Enterprise
    from tools._workspace_nodes import handlers

    calls = []
    model = "qwen3-1.7b"

    def simulate(
        question: str, history: list[dict[str, str]], article: str, selected: str
    ) -> dict[str, Any]:
        assert selected == model and "30 days" in article
        calls.append(question)
        return dict(
            model="wrong" if bad else model,
            usage=dict(prompt_tokens=12, completion_tokens=7),
            choices=[
                dict(
                    finish_reason="stop",
                    message=dict(role="assistant", content="Return within 30 days."),
                )
            ],
        )

    monkeypatch.setattr(_workspace_answer, "_request", simulate)
    with cluster() as env, patch.dict(
        os.environ, env, clear=True
    ), ExitStack() as stack:
        team = Enterprise.open_lab(True, None, runtime=True, model=model)
        team.bind("synthetic-keys")
        db = team.store._db
        bound = handlers("red", model)
        workers = [
            stack.enter_context(worker(db, "red", model, node, node, bound[node]))
            for node in NODES
        ]
        with ThreadPoolExecutor(1) as pool:
            future = pool.submit(team.work, "red", "alice", WORK)
            deadline = monotonic() + 6
            for agent in workers:
                while not agent.run_once():
                    assert monotonic() < deadline
                    sleep(0.025)
            if bad:
                with pytest.raises(Uncertain):
                    future.result(timeout=5)
                with pytest.raises(Uncertain):
                    team.work("red", "alice", WORK)
                assert not workers[-1].run_once()
                assert team.store.report("red") == []
            else:
                item = future.result(timeout=5)["items"][0]
                assert model in item["source"] and "unverified" in item["source"]
                assert item["draft"] == "Return within 30 days."
                assert team.work("red", "alice", WORK)["items"] == [item]
                report = AgentReport(team.store, "red").snapshot()
                assert report["summary"]["costNusd"] == 3300
                assert report["summary"]["promptTokens"] == 12
                assert report["events"][0]["modelId"] == model
            assert calls == [WORK["question"]]


def test_worker_lost_after_claim() -> None:
    """A process dies on a pure task. Its replacement uses generation two."""
    pytest.importorskip("pg8000")
    import subprocess

    from tools._workspace_enterprise import Enterprise

    with cluster() as env, patch.dict(
        os.environ, env, clear=True
    ), ExitStack() as stack:
        team = Enterprise.open_lab(True, None, runtime=True)
        team.bind("synthetic-keys")
        with ThreadPoolExecutor(1) as pool:
            events: list[dict[str, Any]] = []
            result = pool.submit(team.work, "red", "alice", WORK, notify=events.append)
            probe = """
from maple.durable import Database
from tools._workspace_engine import worker
import os,time
def stop(*args):
    os._exit(17)
with worker(Database.from_env(),"red",None,"router","lost",stop) as claimant:
    for i in range(100):
        claimant.run_once()
        time.sleep(.025)
"""
            lost = subprocess.run(
                [sys.executable, "-c", probe], timeout=10, env=env, check=False
            )
            assert lost.returncode == 17
            for node in NODES:
                stack.enter_context(launch(env, node))
            assert result.result(timeout=16)["items"][0]["source"] == "Returns policy"
            assert [
                e["attempt"]
                for e in events
                if e["stage"] == "router" and e["kind"] == "claimed"
            ] == [1, 2]
            assert len(team.store.report("red")) == 1
