"""Isolated two-process Workspace fixture. No site credentials or database."""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Iterator

from tests.studio_lab import _cluster


@contextmanager
def launch(
    socket: str, *, initialize: bool = False, enterprise: bool = False
) -> Iterator[dict[str, Any]]:
    args = [sys.executable, "-m", "tools.workspace", "--team"]
    if enterprise:
        args.append("--enterprise")
    if initialize:
        args.append("--init-team")
    with subprocess.Popen(
        args,
        env={
            "PATH": os.environ["PATH"],
            "MAPLE_PG_USER": "owner",
            "MAPLE_PG_DATABASE": (
                "maple_workspace_enterprise" if enterprise else "maple_workspace_lab"
            ),
            "MAPLE_PG_SOCKET": socket,
        },
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            if not process.stdout or not select.select([process.stdout], [], [], 20)[0]:
                raise RuntimeError("Workspace did not start")
            line = process.stdout.readline()
            if not line:
                raise RuntimeError("Workspace exited")
            yield json.loads(line)
        finally:
            if process.stdin:
                process.stdin.close()
            try:
                process.wait(timeout=6)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
                raise


@contextmanager
def cluster(*, enterprise: bool = False) -> Iterator[str]:
    with TemporaryDirectory(prefix="ws-") as tmp, ExitStack() as stack:
        owner = _cluster(Path(tmp) / "db", stack)
        with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute(
                "CREATE DATABASE maple_workspace_enterprise"
                if enterprise
                else "CREATE DATABASE maple_workspace_lab"
            )
        assert owner.unix_sock
        yield owner.unix_sock


if __name__ == "__main__":
    with cluster() as socket, launch(socket, initialize=True) as a, launch(socket) as b:
        print(json.dumps([a, b]), flush=True)
        sys.stdin.readline()
