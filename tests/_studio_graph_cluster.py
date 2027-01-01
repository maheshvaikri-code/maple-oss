"""Synthetic execution only. Trust the owner and local PostgreSQL tools."""

from __future__ import annotations

import hashlib
import os
import shutil
import signal
import stat
import subprocess
import tempfile
import time
from contextlib import ExitStack, closing
from dataclasses import replace
from pathlib import Path

from maple.durable import Database
from tools._studio_graph_home import Home, _digest, _directory
from tools._workspace_store import _private

_TIMEOUT = 30
_START_TIMEOUT = 30


def _binary(name: str) -> Path:
    path = shutil.which(name)
    if not path:
        raise OSError(f"Missing local PostgreSQL tool: {name}")
    return Path(path).absolute()


def _identity(data: Path) -> str:
    """Check every entry before starting, including PostgreSQL's own config."""
    _directory(data)
    if (data / "postmaster.pid").exists():
        raise ValueError("Graph database may still be running")
    pending = [data]
    while pending:
        for item in pending.pop().iterdir():
            info = item.lstat()
            if stat.S_ISDIR(info.st_mode):
                _private(info, 0o700)
                pending.append(item)
            else:
                _private(info, 0o600)
    # pg_control begins with the immutable 64-bit system identifier.
    with (data / "global" / "pg_control").open("rb") as stream:
        ident = stream.read(8)
    if len(ident) != 8:
        raise ValueError("Expected an intact PostgreSQL graph database")
    hashes = []
    for name in (
        "PG_VERSION",
        "postgresql.conf",
        "postgresql.auto.conf",
        "pg_hba.conf",
        "pg_ident.conf",
    ):
        with (data / name).open("rb") as stream:
            content = stream.read(1024 * 1024)
            if not content or stream.read(1):
                raise ValueError("Invalid graph database configuration")
            hashes.append(hashlib.sha256(content).hexdigest())
    return _digest([data.name, ident.hex(), *hashes])


def _stop(server: subprocess.Popen[bytes]) -> None:
    # Signal only our direct child, never a PID read from persistent storage.
    server.send_signal(signal.SIGINT)
    try:
        server.wait(timeout=_TIMEOUT)
    except subprocess.TimeoutExpired:
        server.kill()
        server.wait(timeout=_TIMEOUT)
        raise


def _start(data: Path, stack: ExitStack) -> Database:
    executable = _binary("postgres")
    env = {"PATH": os.environ["PATH"], "LC_ALL": "C"}
    with tempfile.TemporaryFile() as output:
        subprocess.run(
            [executable, "--version"],
            env=env,
            timeout=_TIMEOUT,
            check=True,
            stdout=output,
            stderr=subprocess.DEVNULL,
        )
        output.seek(0)
        version = output.read(512)
    major = (data / "PG_VERSION").read_bytes().strip()
    if not version.startswith(b"postgres (PostgreSQL) " + major + b"."):
        raise ValueError("Use the PostgreSQL major version in PG_VERSION")
    directory = stack.enter_context(tempfile.TemporaryDirectory(prefix="mg-"))
    socket = Path(directory) / ".s.PGSQL.5432"
    server = subprocess.Popen(
        [
            executable,
            "-D",
            ".",
            "-k",
            directory,
            "-p",
            "5432",
            "-c",
            "listen_addresses=",
            "-c",
            "unix_socket_permissions=0700",
            "-c",
            "shared_buffers=16MB",
        ],
        cwd=data,
        env=env,
        start_new_session=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    stack.callback(_stop, server)
    deadline = time.monotonic() + _START_TIMEOUT
    while server.poll() is None:
        if time.monotonic() >= deadline:
            raise TimeoutError("Graph database startup timed out")
        if socket.is_socket():
            pid = (data / "postmaster.pid").read_text().splitlines()
            if (
                len(pid) >= 8
                and pid[0] == str(server.pid)
                and pid[7].strip() == "ready"
            ):
                return Database("owner", "postgres", unix_sock=str(socket))
        time.sleep(0.05)
    raise RuntimeError(f"Graph DB start failed (exit {server.returncode})")


def execution(
    home: Home, stack: ExitStack, tenant: str, workspace: str, environment: str
) -> tuple[Database, bool]:
    """Open one workflows database under the exclusive launcher lock."""
    if not home.recover or environment not in ("development", "staging"):
        raise ValueError("Expected a persistent local graph environment")
    shared = home._store("shared")
    known = shared.load()
    label = _digest(["execution", tenant, workspace, environment])
    data = home.path / label
    reopened = label in known
    if reopened != data.exists():
        raise ValueError("Incomplete graph database. Restore a backup.")
    if not reopened:
        data.mkdir(mode=0o700)
        subprocess.run(
            [
                _binary("initdb"),
                "-D",
                ".",
                "-U",
                "owner",
                "--auth-local=trust",
                "--auth-host=reject",
                "-E",
                "UTF8",
                "-c",
                "listen_addresses=",
                "-c",
                "unix_socket_directories=.",
                "--no-clean",
            ],
            cwd=data,
            env={"PATH": os.environ["PATH"], "LC_ALL": "C"},
            check=True,
            timeout=_TIMEOUT,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    identity = _identity(data)
    if reopened and known[label] != identity:
        raise ValueError("Mismatched graph database or configuration")
    server = _start(data, stack)
    owner = replace(server, database="workflows")
    if not reopened:
        with closing(server.connect()) as conn, closing(conn.cursor()) as cur:
            conn.autocommit = True
            cur.execute("CREATE DATABASE workflows")
        owner.install()
        shared.save({**known, label: identity})
    else:
        with owner._transaction() as cur:
            cur.execute("SELECT 1 FROM maple_v1.runs LIMIT 0")
    return owner, reopened
