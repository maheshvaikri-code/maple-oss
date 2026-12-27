"""Private source processes, journal custody and notification receivers."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from threading import Thread
from time import time

import pytest

from tests.studio_issuer import Issuer
from tests.studio_lab import TENANT, WORKSPACE, _cluster, _observations, prepare
from tools._studio_control import fleet
from tools._studio_receiver import Receiver

_EAST = dict(queue=3, errors=1, capacity=80, slo_bp=9990, sla_bp=9900)
RULE_MAP = json.dumps(dict(east=_EAST, west=dict(_EAST, queue=5, errors=2)))

pytestmark = pytest.mark.skipif(
    os.name != "posix" or sys.version_info < (3, 11),
    reason="Private Studio and durable database require POSIX and Python 3.11+",
)


def test_private_receivers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SSL_CERT_FILE", "")
    seen = []
    statuses = [503, 204, 302, 204]

    class Sink(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: object) -> None:
            pass

        def do_POST(self) -> None:
            seen.append(
                (
                    self.path,
                    self.headers["Idempotency-Key"],
                    json.loads(self.rfile.read(int(self.headers["Content-Length"]))),
                )
            )
            self.send_response(statuses.pop(0))
            self.send_header("Location", "/ignored")
            self.end_headers()

    with ExitStack() as stack:
        host = stack.enter_context(Issuer(tmp_path))
        host.RequestHandlerClass = Sink
        t = Thread(target=host.serve_forever)
        t.start()
        stack.callback(t.join)
        stack.callback(host.shutdown)
        item = dict(
            id="f" * 32, at=42, cluster="east", code="runtime.queue", status="warning"
        )
        ca = tmp_path / "issuer.pem"
        hook = Receiver(host.server_port, ca, "webhook")
        with pytest.raises(OSError):
            hook(item)
        hook(item)
        assert seen[0] == seen[1] == ("/events", item["id"], item)
        with pytest.raises(ValueError):
            hook(item)
        Receiver(host.server_port, ca, "chat")(item)
        assert (
            len(seen) == 4
            and seen[-1][0] == "/chat"
            and item["code"] in seen[-1][2]["text"]
        )
        other = tmp_path / "other"
        other.mkdir()
        with Issuer(other):
            with pytest.raises(OSError):
                Receiver(host.server_port, other / "issuer.pem", "chat")(item)
        assert len(seen) == 4


def test_reporting_processes(tmp_path: Path) -> None:
    import tempfile

    with tempfile.TemporaryDirectory(dir="/tmp") as tmp, ExitStack() as stack:
        root = Path(tmp)
        owner = _cluster(root / "pg", stack)
        runtime = prepare(owner, stack)
        _observations(root / "ledger")
        env = {k: v for k, v in os.environ.items() if not k.startswith("MAPLE_")}
        env.update(
            MAPLE_REPORT_USER="reporter",
            MAPLE_PG_DATABASE="postgres",
            MAPLE_PG_SOCKET=str(owner.unix_sock),
            MAPLE_RUNTIME_USER="observer",
            MAPLE_RUNTIME_DATABASE="workflows",
            MAPLE_RUNTIME_SOCKET=str(runtime.unix_sock),
        )
        directory = root / "profile"
        directory.touch(mode=0o600)
        scope = ["--tenant", TENANT, "--workspace", WORKSPACE]
        local = ["--directory", str(directory), "--control-rules", RULE_MAP]
        config = local + ["--control-journal", str(root / "live")]

        def run(
            action: str, args: list[str], body: bytes = b"", success: bool = True
        ) -> bytes:
            reply = subprocess.run(
                [sys.executable, "-m", "tools.studio_fleet", action, *scope, *args],
                input=body,
                env=env,
                timeout=20,
                capture_output=True,
            )
            assert (reply.returncode == 0) == success, reply.stderr
            assert b"test-only-secret" not in reply.stdout + reply.stderr
            return reply.stdout

        once = ["--cluster", "east", "--limit", "1"]
        for key, value in (
            ("MAPLE_REPORT_USER", "owner"),
            ("MAPLE_RUNTIME_USER", "owner"),
            ("MAPLE_REPORT_USER", "author"),
            ("MAPLE_RUNTIME_USER", "runner"),
        ):
            saved = env[key]
            env[key] = value
            assert not run("collect", once, success=False)
            env[key] = saved
        del env["MAPLE_REPORT_USER"]
        env["MAPLE_PG_USER"] = "owner"
        assert not run("collect", once, success=False)
        env["MAPLE_REPORT_USER"] = "reporter"
        frames = run(
            "collect",
            [
                "--cluster",
                "east",
                "--interval",
                "1",
                "--limit",
                "2",
                "--observe-ledger",
                str(root / "ledger"),
                "--observe-workspace",
                WORKSPACE,
            ],
        )
        assert len(frames.splitlines()) == 2
        assert b"supplier-screening" not in frames
        run("receive", config + ["--cluster", "east"], frames)
        run("receive", config + ["--cluster", "west"], frames, False)
        run("receive", config + ["--cluster", "east"], frames, False)
        witness = (
            run("backup", config + ["--target", str(root / "copy")]).decode().strip()
        )
        assert len(witness) == 64
        (root / "live").rename(root / "offline")
        run(
            "restore",
            local
            + [
                "--backup",
                str(root / "copy"),
                "--witness",
                witness,
                "--target",
                str(root / "restored"),
            ],
        )
        db, _ = fleet(
            root / "restored", TENANT, WORKSPACE, RULE_MAP, "Directory", directory
        )
        rows = db.read(int(time() * 1000))
        assert rows["clusters"][0]["points"][-1]["tokens"] == "6120"
        assert rows["clusters"][1]["points"] == []
        assert len(rows["outbox"]) == 2
        assert {r["code"] for r in rows["outbox"]} == {
            "runtime.queue",
            "observe.errors",
        }


def test_restored_journal_refuses_prior_queue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tools._studio_control_store import Store
    from tools._studio_recovery import backup, restore

    monkeypatch.setenv("SSL_CERT_FILE", "")
    tmp_path.chmod(0o700)
    with Issuer(tmp_path) as server:
        receiver = Receiver(server.server_port, tmp_path / "issuer.pem", "chat")
        store = Store(tmp_path / "live", "lab", "ops", ["east"])
        witness = backup(store, tmp_path / "backup")
        q = receiver.queue(tmp_path / "queue", store)
        item = dict(
            id="a" * 32, cluster="east", at=1, code="runtime.queue", status="warning"
        )
        q.ingest([item], 1)

        def reject(_: dict) -> None:
            raise ValueError

        assert q.deliver(reject, 1) == "dead"
        q.command("east", "author", "b" * 32, dict(op="requeue", id=item["id"]), 2)
        restored = restore(
            store, tmp_path / "backup", tmp_path / "restored", witness, 3
        )
        with pytest.raises(ValueError):
            receiver.queue(tmp_path / "queue", restored)
        assert (
            receiver.queue(tmp_path / "new", restored).report("east", 4)["dead"] == []
        )
