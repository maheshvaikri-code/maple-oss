"""Explicit local trial only. Use python -m tests.production_qwen_trial."""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from maple.durable.graph_runtime import install_dispatch
from maple.observe import Ledger
from tests.studio_lab import _cluster
from tools._production_dialog import Dialog
from tools._production_gate import control, install
from tools._production_manifest import load
from tools.production_agent import manifest


def main() -> None:
    if not __debug__ or os.name != "posix" or os.geteuid() == 0:
        raise SystemExit("Use a private unprivileged POSIX test host with assertions")
    endpoint = "http://127.0.0.1:6930/v1"
    model = "qwen3-8b"
    with TemporaryDirectory(prefix="qwen-", dir="/tmp") as folder, ExitStack() as stack:
        root = Path(folder)
        release = root / "release.json"
        release.touch(mode=0o600)
        release.write_text(
            json.dumps(manifest("trial", "orders", "r1", endpoint, model))
        )
        bundle = load(release)
        item = bundle.select("answer@r1")
        owner = _cluster(root / "db", stack)
        owner.install()
        install_dispatch(owner)
        install(owner, item.workspace)
        item.define(owner)
        with owner._transaction() as cur:
            for login in ("sender", "runner", "publisher", "checker"):
                cur.execute(f"CREATE ROLE {login} LOGIN")
        owner.grant("sender", item.workspace, "submitter")
        owner.grant("runner", item.workspace, "worker", item.capability)
        owner.grant("publisher", item.workspace, "operator")
        owner.grant("checker", item.workspace, "approver")
        sender = replace(owner, user="sender")
        operator = replace(owner, user="publisher")
        doc = root / "policy.md"
        doc.write_text("Returns are accepted for 30 days.")
        review = root / "review"
        review.mkdir(mode=0o700)
        roles = {
            "a": ("trial", "orders", "alice", "author"),
            "b": ("trial", "orders", "bob", "reviewer"),
        }
        dialog = Dialog(
            sender,
            bundle,
            item.capability,
            review,
            [doc],
            roles.__getitem__,
            author="alice",
            reviewer="bob",
        )
        stack.callback(dialog.close)
        draft = dialog.ask(
            "a",
            dict(
                threadId="order",
                runId="one",
                messages=[dict(id="m", role="user", content="Returns")],
            ),
        )
        question = (
            "How many days are returns accepted? "
            "Reply with the number only. /no_think\n" + draft["draft"]
        )
        dialog.decide(
            "a", dict(threadId="order", revision=1, action="submit", draft=question)
        )
        receipt = dialog.decide(
            "b", dict(threadId="order", revision=2, action="approve")
        )["items"][0]["receipt"]
        assert owner.unix_sock
        env = dict(
            PATH=os.environ["PATH"],
            MAPLE_MODEL_KEY=secrets.token_hex(16),
            MAPLE_PG_USER="runner",
            MAPLE_PG_DATABASE=owner.database,
            MAPLE_PG_SOCKET=owner.unix_sock,
        )
        proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "tools.production_agent",
                "--endpoint",
                endpoint,
                "--model",
                model,
                "serve",
                str(release),
                item.capability,
                str(root),
                "local",
                "--tokens-per-minute",
                "2048",
            ],
            env=env,
        )
        try:
            deadline = monotonic() + 40
            while not control(operator, item)["ready"]:
                assert proc.poll() is None and monotonic() < deadline
                sleep(0.1)
            control(operator, item, "propose", 0)
            control(replace(owner, user="checker"), item, "approve", 1)
            start = monotonic()
            rid = dialog.deliver("a", "order", receipt)
            control(operator, item, "pause", 2)
            assert dialog.deliver("a", "order", receipt) == rid
            while True:
                row = item.plan.status(sender, rid)
                if row["state"] == "completed":
                    break
                assert row["state"] not in ("failed", "needs_reconciliation"), row[
                    "state"
                ]
                assert proc.poll() is None and monotonic() < deadline
                sleep(0.1)
            answer = row["checkpoint"]["state"]["answer"]
            assert (
                answer.split("</think>")[-1].strip() == "30"
            ), "unexpected synthetic answer"
            events = Ledger(root / "observe.db", "trial").read()
            assert [e.kind for e in events] == ["agent"]
            print(
                f"{model} approved=1 deliveries=2 unique=1 answer=30 "
                f"agent_events=1 elapsed_s={monotonic()-start:.3f}"
            )
        finally:
            if proc.poll() is None:
                proc.terminate()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
                raise
        assert proc.returncode == 0


if __name__ == "__main__":
    main()
