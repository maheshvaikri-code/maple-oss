"""Disposable socket database, two gateways and three MAPLE worker processes."""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
from collections.abc import Iterator
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from tests.studio_lab import _cluster

NODES = ("router", "researcher", "evaluator")


@contextmanager
def cluster() -> Iterator[dict[str, str]]:
    with TemporaryDirectory(prefix="rt-") as tmp, ExitStack() as stack:
        db = _cluster(Path(tmp) / "db", stack)
        with closing(db.connect()) as con, closing(con.cursor()) as cur:
            con.autocommit = True
            cur.execute("CREATE DATABASE maple_workspace_runtime")
        assert db.unix_sock
        yield dict(
            PATH=os.environ["PATH"],
            MAPLE_PG_USER="owner",
            MAPLE_PG_DATABASE="maple_workspace_runtime",
            MAPLE_PG_SOCKET=db.unix_sock,
        )


@contextmanager
def launch(
    env: dict[str, str], node: str | None = None, *, initialize: bool = False
) -> Iterator[dict[str, Any]]:
    args = (
        ["tools.workspace_runtime_worker", node]
        if node
        else ["tools.workspace", "--team", "--enterprise", "--runtime"]
    )
    if initialize:
        args.append("--init-team")
    with subprocess.Popen(
        [sys.executable, "-m", *args],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as proc:
        try:
            if not proc.stdout or not select.select([proc.stdout], [], [], 25)[0]:
                raise RuntimeError("runtime launch timeout")
            line = proc.stdout.readline()
            if not line:
                raise RuntimeError("runtime process exited")
            yield json.loads(line)
        finally:
            if proc.stdin:
                proc.stdin.close()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.terminate()
                raise


if __name__ == "__main__":
    with cluster() as env, launch(env, initialize=True) as first, launch(
        env
    ) as second, ExitStack() as stack:
        for node in NODES:
            stack.enter_context(launch(env, node))
        print(json.dumps([first, second]), flush=True)
        sys.stdin.readline()
