"""Exercise the model worker on a private PostgreSQL cluster and loopback only."""

from __future__ import annotations

import json
import os
import secrets
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Event
from time import monotonic, sleep
from unittest.mock import patch

import pytest

from maple.durable import Database, DurableError
from maple.durable.graph_runtime import install_dispatch
from maple.observe import Ledger
from tests import test_studio_shared
from tools._production_gate import control, install
from tools._production_manifest import load
from tools._production_service import event
from tools.production_agent import manifest, run

cluster = test_studio_shared.cluster


@pytest.mark.parametrize(
    "endpoint",
    [
        "http://example.org",
        "https://user@example.org",
        "https://example.org/?key=value",
        "https://example.org:99999",
        "http://127.0.0.1.evil",
    ],
)
def test_reject_endpoint(endpoint: str) -> None:
    with pytest.raises(ValueError):
        manifest("northstar", "orders", "r1", endpoint, "model")


def test_agent_tenant_limit() -> None:
    with pytest.raises(ValueError):
        manifest("t" * 65, "orders", "r1", "https://example.org", "model")


@pytest.mark.durable
@pytest.mark.skipif(os.name != "posix", reason="POSIX manifest required")
def test_model_effect(
    cluster: Database, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pytest.importorskip("openai")
    key = secrets.token_hex(16)
    monkeypatch.setenv("MAPLE_MODEL_KEY", key)
    calls = []

    class Model(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            data = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            calls.append(
                (
                    self.path,
                    self.headers.get("Authorization") == f"Bearer {key}",
                    data["model"],
                )
            )
            if len(calls) == 2:
                self.send_response(307)
                self.send_header("Location", "/unexpected")
                self.end_headers()
                return
            body = json.dumps(
                dict(
                    id="resp-fixture",
                    object="chat.completion",
                    created=1,
                    model="model",
                    choices=[
                        dict(
                            index=0,
                            finish_reason="stop",
                            message=dict(role="assistant", content="approved-reply"),
                        )
                    ],
                    usage=dict(prompt_tokens=20, completion_tokens=1, total_tokens=21),
                )
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

    with ThreadingHTTPServer(("127.0.0.1", 0), Model) as server:
        endpoint = f"http://127.0.0.1:{server.server_port}/v1"
        path = tmp_path / "release"
        path.touch(mode=0o600)
        path.write_text(
            json.dumps(manifest("northstar", "orders", "r1", endpoint, "model"))
        )
        item = load(path).select("answer@r1")
        cluster.install()
        install_dispatch(cluster)
        install(cluster, item.workspace)
        item.define(cluster)

        def role(name: str) -> Database:
            login = "model_" + name
            with cluster._transaction() as cur:
                cur.execute(f"CREATE ROLE {login} LOGIN")
            if name == "worker":
                cluster.grant(login, item.workspace, name, item.capability)
            else:
                cluster.grant(login, item.workspace, name)
            return replace(cluster, user=login)

        runner, operator, approver, sender = map(
            role, ["worker", "operator", "approver", "submitter"]
        )
        stop = Event()
        with pytest.raises(DurableError, match="PLAN_MISMATCH"):
            run(
                path,
                item.capability,
                endpoint,
                "changed",
                tmp_path,
                "agent",
                10240,
                stop,
            )
        with patch.object(
            Database, "from_env", return_value=runner
        ), ThreadPoolExecutor(2) as pool:
            pool.submit(server.serve_forever)
            task = pool.submit(
                run,
                path,
                item.capability,
                endpoint,
                "model",
                tmp_path,
                "agent",
                10240,
                stop,
            )
            try:
                deadline = monotonic() + 15
                while not control(operator, item)["ready"]:
                    assert not task.done() and monotonic() < deadline
                    sleep(0.05)
                control(operator, item, "propose", 0)
                control(approver, item, "approve", 1)
                rid = event(
                    sender, item, "source", "stable", {"question": "synthetic question"}
                )
                while True:
                    receipt = item.plan.status(sender, rid)
                    if receipt["state"] == "completed":
                        break
                    assert (
                        receipt["state"] != "failed"
                        and not task.done()
                        and monotonic() < deadline
                    ), receipt
                    sleep(0.1)
                assert "approved-reply" in json.dumps(receipt)
                for n, text in enumerate(["   ", "x" + " " * 4096]):
                    denied = event(
                        sender, item, "source", f"invalid-{n}", {"question": text}
                    )
                    while item.plan.status(sender, denied)["state"] != "failed":
                        assert not task.done() and monotonic() < deadline
                        sleep(0.05)
                assert calls == [("/v1/chat/completions", True, "model")]
                records = Ledger(tmp_path / "observe.db", "northstar").read()
                assert [e.kind for e in records] == ["agent"]
                assert "approved-reply" not in str(records)
                unknown = event(
                    sender, item, "source", "redirect", {"question": "redirect trial"}
                )
                while (
                    item.plan.status(sender, unknown)["state"] != "needs_reconciliation"
                ):
                    assert not task.done() and monotonic() < deadline, item.plan.status(
                        sender, unknown
                    )
                    sleep(0.05)
                assert len(calls) == 2
                assert calls[1] == calls[0]
            finally:
                stop.set()
                server.shutdown()
                task.result(timeout=10)
