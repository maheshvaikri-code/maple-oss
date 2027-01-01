"""Reopen private PostgreSQL checkpoints through fresh Studio listeners."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from time import monotonic, sleep
from typing import Any

import pytest

from maple.durable.registry import Registry
from tests import studio_lab
from tests._studio_graph_lifecycle import Lifecycle
from tests.studio_graph_runtime_lab import _invoice
from tests.test_management_studio import request
from tests.test_studio_project_router import catalog
from tools import management_studio
from tools._studio_graph_home import Home

_Row = dict[str, Any]


def test_recovery_requires_persistent_unified_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for flag in (["--unified"], ["--graph-home", str(tmp_path)]):
        monkeypatch.setattr(sys, "argv", ["studio_lab", "--recover-graphs", *flag])
        with pytest.raises(SystemExit) as error:
            studio_lab.main()
        assert error.value.code == 2
    with ExitStack() as stack, pytest.raises(ValueError, match="persistent"):
        Home(tmp_path, stack, persistent=False, recover=True)


def _interrupt(runtime: Lifecycle, cap: str) -> None:
    """Leave an actual unexpired dispatch without publishing its outcome."""
    item = runtime._approved[cap]
    worker = replace(runtime._owner, user="graph_worker")
    agent = "lost"
    token = Registry(worker, item.workspace).register(agent, [cap], ttl=300)
    item.plan.submit(runtime._sender, "uncertain", {"amount": 1})
    auth = dict(agent=agent, token=token)
    claim = item.plan._call(worker, "uncertain", "claim", ttl=300, **auth)
    assert item.plan._call(
        worker,
        "uncertain",
        "dispatch",
        generation=claim["generation"],
        intent="synthetic-intent",
        **auth,
    )


@pytest.mark.parametrize("recover", [False, True])
def test_restart_requires_review_and_preserves_receipt(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    recover: bool,
) -> None:
    if (
        not all(shutil.which(tool) for tool in ("pg_ctl", "initdb", "postgres"))
        or importlib.util.find_spec("pg8000") is None
        or getattr(os, "geteuid", lambda: 0)() == 0
    ):
        pytest.skip("requires local unprivileged PostgreSQL tools")
    folder = tmp_path / "home"
    folder.mkdir(mode=0o700)
    ports: list[management_studio.StudioServer] = []
    runtimes: list[Lifecycle] = []
    listener = management_studio.StudioServer
    bind = Home.bind

    def capture(*args: Any, **kwargs: Any) -> management_studio.StudioServer:
        port = listener(*args, **kwargs)
        ports.append(port)
        return port

    def attach(home: Home, lab: Any, stage: str, runtime: Lifecycle) -> Any:
        runtimes.append(runtime)
        return bind(home, lab, stage, runtime)

    previous: _Row = {}
    run: _Row = dict(runId="order", capability="invoice@v1")
    inputs = {"amount": 12500}

    def exercise() -> str:
        key = json.loads(capsys.readouterr().out)["graphApprovalKey"]
        author, reviewer = ports
        dev = catalog(author)["projects"][0]["environments"]["development"]["id"]
        runtime = runtimes[0]
        assert (runtime._owner.unix_sock != runtime._source.unix_sock) is recover

        def send(
            op: str, *, review: bool = False, design: bool = False, **fields: Any
        ) -> _Row:
            status, raw = request(
                reviewer if review else author,
                "/api/graph-designer" if design else "/api/graph-lifecycle",
                json.dumps(dict(op=op, **fields)).encode(),
                **{"X-Maple-Project": dev},
            )
            assert status == 200 and key.encode() not in raw
            return dict(json.loads(raw))

        def wait(state: str, rid: str = "order") -> _Row:
            deadline = monotonic() + 12
            while True:
                rows = send("overview", review=True)["runs"]
                for row in rows:
                    if row["runId"] == rid and row["state"] == state:
                        return dict(row)
                assert monotonic() < deadline, rows
                sleep(0.05)

        assert send("project-info")["recover"] is recover
        assert not send("overview")["releases"]
        assert not send("catalog")["deployments"]
        assert "error" in send("submit", **run, inputs=inputs)
        if not previous:
            doc = _invoice().document
            doc["policy"]["tenant"] = "studio"
            doc["graph"]["state"]["tag"] = "string"
            doc["graph"]["nodes"]["prepare"]["writes"] = ["tag"]
            assert send("save", design=True, base=0, document=doc)["version"] == 1
        if not previous or recover:
            assert (
                send(
                    "simulate",
                    design=True,
                    version=1,
                    inputs=inputs,
                    outputs={
                        "prepare": {"tag": "saved"},
                        "release": {"receipt": "synthetic"},
                    },
                    approve=False,
                    fault=None,
                )["status"]
                == "interrupted"
            )
        suite = [dict(inputs={"amount": 1}, expect={"tag": "saved"}, contains={})]
        if not previous:
            result = send(
                "component-test",
                version=1,
                revision=0,
                bindings={"prepare": {"kind": "fixed", "values": {"tag": "saved"}}},
                suite=suite,
            )
            assert result["evidence"]["passed"]
        else:
            assert "error" in send("propose", version=1)
            if recover:
                assert "error" in send(
                    "component-test", version=1, revision=0, bindings={}, suite=suite
                )
            assert send("project-retest", version=1)["evidence"]["passed"]
        release = send("propose", version=1)["releases"][0]
        assert release["simulation"] == 1 and not release["running"]
        decision = dict(version=1, fingerprint=release["fingerprint"], approve=True)
        if previous:
            assert key != previous["key"] and decision == previous["release"]
            assert "error" in send(
                "decide", review=True, **decision, key=previous["key"]
            )
            with runtime._owner._transaction() as cur:
                cur.execute(
                    "SELECT 1 FROM maple_v1.grants WHERE principal='graph_worker'"
                )
                assert not cur.fetchone()
        result = send("decide", review=True, **decision, key=key)
        assert result["releases"][0]["running"]
        if previous and not recover:
            assert not result["runs"]
            assert "error" in send("status", **run)
            return ""
        if not previous:
            for rid in ("order", "approved"):
                assert "error" not in send(
                    "submit", capability=run["capability"], runId=rid, inputs=inputs
                )
            pending = wait("awaiting_approval")
            unused = wait("awaiting_approval", "approved")
            assert not send(
                "control-pause",
                review=True,
                version=1,
                fingerprint=release["fingerprint"],
                revision=result["releases"][0]["revision"],
                key=key,
            )["releases"][0]["running"]
            assert "error" not in send(
                "approve",
                review=True,
                runId="approved",
                decision=unused["decision"],
                key=key,
            )
            _interrupt(runtime, run["capability"])
            previous.update(key=key, pending=pending, release=decision)
            return ""
        uncertain = wait("needs_reconciliation", "uncertain")
        assert uncertain["events"][-1]["event"] == "uncertain"
        assert wait("awaiting_approval", "approved")["decision"]
        if "receipt" in previous:
            assert send("status", **run) == previous["receipt"]
            # Simulate a mismatched restore only in the final temporary session.
            with runtime._owner._transaction() as cursor:
                cursor.execute(
                    "UPDATE public.studio_pins SET fingerprint=%s WHERE version=1",
                    ("0" * 64,),
                )
            return ""
        current = wait("awaiting_approval")
        old = previous["pending"]
        assert current["completed"] == old["completed"] == ["prepare"]
        assert current["events"][: len(old["events"])] == old["events"]
        assert current["decision"] != old["decision"]
        assert "error" in send(
            "approve", review=True, runId="order", decision=old["decision"], key=key
        )
        assert "error" in send(
            "approve",
            review=True,
            runId="order",
            decision=current["decision"],
            key=previous["key"],
        )
        assert "error" not in send(
            "approve", review=True, runId="order", decision=current["decision"], key=key
        )
        wait("completed")
        receipt = send("status", **run)
        assert [e["event"] for e in receipt["events"]].count("consume") == 1
        assert send("submit", **run, inputs=inputs) == receipt
        assert "error" in send("submit", **run, inputs={"amount": 42})
        previous.update(receipt=receipt, key=key)
        return ""

    monkeypatch.setattr(management_studio, "StudioServer", capture)
    monkeypatch.setattr(Home, "bind", attach)
    monkeypatch.setattr("builtins.input", exercise)
    monkeypatch.setattr(
        sys,
        "argv",
        ["studio_lab", "--unified", "--graph-home", str(folder)]
        + (["--recover-graphs"] if recover else []),
    )
    for _ in range(3 if recover else 2):
        ports.clear()
        runtimes.clear()
        studio_lab.main()
    if recover:
        with ExitStack() as stack, pytest.raises(ValueError, match="--recover-graphs"):
            Home(folder, stack)
        for _ in range(2):
            ports.clear()
            with pytest.raises(ValueError, match="Incomplete graph pins"):
                studio_lab.main()
            assert not ports
