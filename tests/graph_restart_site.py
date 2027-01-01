"""Opt-in synthetic recovery drill. Only fixed arithmetic leaves the coordinator."""

from __future__ import annotations

import os
import selectors
import subprocess
import tempfile
import time
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path

from maple.autonomy.workflow import NodeHandler, WorkflowContext
from maple.durable import DurableError
from maple.durable.graph_runtime import Deployment
from maple.durable.registry import Registry
from tests.studio_lab import _cluster
from tools.durable_restore_drill import _server

WORKER = """
import sys
data = sys.stdin.buffer.read(4)
if data not in (b'20\\n', b'21\\n'):
    raise SystemExit(1)
number = int(data)
print(number + 1 if number == 20 else number * 2)
"""


def _exchange(
    command: list[str], value: int, expected: int, timeout: float = 30
) -> int:
    """Accept one exact ASCII result and EOF within a shared deadline."""
    if type(value) is not int or (value, expected) not in ((20, 21), (21, 42)):
        raise ValueError("unexpected synthetic operand")
    frame = f"{expected}\n".encode()
    deadline = time.monotonic() + timeout
    with subprocess.Popen(
        [*command, "-I", "-B", "-u", "-c", WORKER],
        env={"PATH": os.defpath},
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as child, selectors.DefaultSelector() as selector:
        try:
            assert child.stdin and child.stdout
            child.stdin.write(f"{value}\n".encode())
            child.stdin.close()
            selector.register(child.stdout, selectors.EVENT_READ)
            reply = b""
            while len(reply) <= len(frame):
                if not selector.select(deadline - time.monotonic()):
                    raise TimeoutError("site response deadline exceeded")
                chunk = os.read(child.stdout.fileno(), len(frame) + 1 - len(reply))
                if not chunk:
                    break
                reply += chunk
            if reply != frame or child.wait(deadline - time.monotonic()):
                raise RuntimeError("invalid site response")
            return int(reply)
        except subprocess.TimeoutExpired:
            raise TimeoutError("site exit deadline exceeded") from None
        finally:
            if child.poll() is None:
                child.kill()


def _deployment() -> Deployment:
    document = dict(
        graph=dict(
            version=1,
            name="arithmetic",
            entry="increment",
            inputs=["seed"],
            state=dict(seed="integer", subtotal="integer", result="integer"),
            nodes=dict(
                increment=dict(next="double", writes=["subtotal"]),
                double=dict(next="__end__", writes=["result"]),
            ),
            required_stages=["node.enter"],
        ),
        policy=dict(
            schema=1,
            tenant="studio",
            revision="v1",
            stages=["node.enter"],
            rules=[
                dict(
                    id="unexpected",
                    stage="node.enter",
                    target="double",
                    effect="deny",
                    when=dict(key="subtotal", op="gte", value=22),
                )
            ],
        ),
        positions={},
        effects=[],
    )
    return Deployment(document, "lab", "v1", "arithmetic-v1")


def run(commands: list[list[str]]) -> dict[str, object]:
    """Run against two trusted Python argv prefixes supplied by the host."""
    if len(commands) != 2 or not all(commands):
        raise ValueError("provide two trusted interpreter commands")
    calls: list[str] = []

    def increment(ctx: WorkflowContext) -> dict[str, int]:
        calls.append("increment")
        return {"subtotal": _exchange(commands[0], ctx.state["seed"], 21)}

    def double(ctx: WorkflowContext) -> dict[str, int]:
        calls.append("double")
        return {"result": _exchange(commands[1], ctx.state["subtotal"], 42)}

    handlers: dict[str, NodeHandler] = {"increment": increment, "double": double}
    with tempfile.TemporaryDirectory(prefix="site-") as tmp:
        data = Path(tmp) / "db"
        with ExitStack() as stack:
            owner = _cluster(data, stack)
            owner.install()
            plan = _deployment().plan
            plan.define(owner)
            with owner._transaction() as cur:
                cur.execute("CREATE ROLE sender LOGIN")
                cur.execute("CREATE ROLE runner LOGIN")
            owner.grant("sender", "lab", "submitter")
            owner.grant("runner", "lab", "worker", plan.cap)
            client = replace(owner, user="sender")
            plan.submit(client, "run", {"seed": 20})
            worker = replace(owner, user="runner")
            registry = Registry(worker, "lab")
            token = registry.register("first", [plan.cap], ttl=90)
            if plan.step(worker, "run", "first", token, handlers, ttl=60) != "ready":
                raise RuntimeError("first transition failed")
            registry.withdraw("first", token)
            saved = plan.status(client, "run")
            if (
                saved["generation"] != 1
                or saved["checkpoint"]["next_node"] != "double"
                or saved["checkpoint"]["state"] != {"seed": 20, "subtotal": 21}
                or calls != ["increment"]
            ):
                raise RuntimeError("unexpected intermediate checkpoint")

        with _server(data) as owner:
            plan = _deployment().plan
            client = replace(owner, user="sender")
            if plan.status(client, "run") != saved:
                raise RuntimeError("checkpoint changed during restart")
            worker = replace(owner, user="runner")
            token = Registry(worker, "lab").register("second", [plan.cap], ttl=90)
            if (
                plan.step(worker, "run", "second", token, handlers, ttl=60)
                != "completed"
            ):
                raise RuntimeError("second transition failed")
            try:
                plan.step(worker, "run", "second", token, handlers)
            except DurableError as exc:
                if str(exc) != "NOT_READY":
                    raise
            else:
                raise RuntimeError("terminal run accepted duplicate dispatch")
            final = plan.status(client, "run")
            state = final["checkpoint"]["state"]
            if (
                final["state"] != "completed"
                or final["generation"] != 2
                or calls != ["increment", "double"]
                or state != {"seed": 20, "subtotal": 21, "result": 42}
            ):
                raise RuntimeError("unexpected terminal checkpoint")
            return dict(
                state=final["state"],
                generation=final["generation"],
                calls=calls,
                checkpoint=state,
            )
