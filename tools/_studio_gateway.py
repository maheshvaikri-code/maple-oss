"""Private resident gateway for supervised, repeatable work over trusted pipes."""

from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from contextlib import ExitStack, contextmanager
from time import monotonic, sleep
from typing import Iterator

from maple.durable import Database
from tools._studio_channel import SCRIPT, Channel
from tools._studio_leases import Busy
from tools._studio_lifecycle import Life
from tools._studio_residents import _attach
from tools._studio_workers import _close

HOSTS = ("east", "west")
# Fixed interpreter source, no interpolation of job or operator data.
WORKER = r"""
import os, resource, signal, sys
if not (sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode):
    sys.exit(78)
if set(os.environ) - {"LC_CTYPE", "__CF_USER_TEXT_ENCODING"}:
    sys.exit(78)
os.environ.clear()
os.chdir("/")
os.umask(0o077)
for kind, limit in ((resource.RLIMIT_CORE, 0), (resource.RLIMIT_FSIZE, 0),
                    (resource.RLIMIT_CPU, 5), (resource.RLIMIT_NOFILE, 32)):
    hard = resource.getrlimit(kind)[1]
    if hard != resource.RLIM_INFINITY:
        limit = min(hard, limit)
    resource.setrlimit(kind, (limit, limit))
signal.alarm(45)
""" + SCRIPT

Workers = dict[str, subprocess.Popen[bytes]]


@contextmanager
def local_workers() -> Iterator[Workers]:
    """Keep both workers across replacement without inherited database access."""
    if os.name != "posix":
        raise ValueError("Worker isolation requires POSIX")
    workers: Workers = {}
    with ExitStack() as stack:
        for host in HOSTS:
            process = subprocess.Popen(
                [sys.executable, "-I", "-B", "-S", "-u", "-c", WORKER],
                env={},
                close_fds=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            stack.callback(_close, process)
            workers[host] = process
        yield workers
    if any(p.returncode != 0 for p in workers.values()):
        raise RuntimeError("Worker failed to drain")


def _acquire(life: Life, owner: str, token: str, wait: float) -> int:
    until = monotonic() + wait
    while True:
        final_probe = monotonic() >= until
        try:
            return life.acquire(owner, token, "embedded", 5)
        except Busy:
            # A Busy observation made before expiry can arrive after the
            # polling deadline. Only a fresh database decision is conclusive.
            if final_probe:
                raise TimeoutError("No gateway lease available") from None
            remaining = until - monotonic()
            if remaining > 0:
                sleep(min(0.05, remaining))


def _child() -> None:
    # Only the private supervisor supplies the configuration and descriptors.
    cfg = json.load(sys.stdin)
    life = Life(Database("owner", "postgres", unix_sock=cfg["socket"]), "demo", "lab")
    owner = cfg["owner"]
    with ExitStack() as stack:
        sessions = {}
        for host, (reader, writer) in cfg["pipes"].items():
            channel = Channel(
                host,
                stack.enter_context(os.fdopen(reader, "rb")),
                stack.enter_context(os.fdopen(writer, "wb")),
            )
            session = _attach(host, channel)
            stack.enter_context(session.resources)
            sessions[host] = session
        epoch = _acquire(life, owner, cfg["token"], 8)
        completed = 0
        while True:
            life.renew(owner, epoch, 5)
            task = life.claim(owner, epoch)
            if task is None:
                break
            life.authorize(owner, epoch, task)
            if not sessions[task["host"]].dispatch(task["skill"], task["value"]):
                raise RuntimeError("Unverified worker response")
            if cfg["crash"]:
                print(json.dumps(dict(epoch=epoch, lost=task)), flush=True)
                os._exit(42)
            life.finish(owner, epoch, task, True)
            completed += 1
        life.release(owner, epoch)
    print(json.dumps(dict(epoch=epoch, completed=completed)))


def gateway(db: Database, token: str, workers: Workers, *, crash: bool = False) -> dict:
    """Start fresh broker and agent processes. Send capabilities via private stdin."""
    if os.name != "posix" or not db.unix_sock or set(workers) != set(HOSTS):
        raise ValueError("Expected private database and both workers")
    pipes = {}
    for key, worker in workers.items():
        if not worker.stdin or not worker.stdout or worker.poll() is not None:
            raise RuntimeError("Worker unavailable")
        pipes[key] = (worker.stdout.fileno(), worker.stdin.fileno())
    owner = secrets.token_hex(16)
    cfg = dict(socket=db.unix_sock, owner=owner, token=token, pipes=pipes, crash=crash)
    result = subprocess.run(
        [
            sys.executable,
            "-B",
            "-c",
            "from tools._studio_gateway import _child; _child()",
        ],
        cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        env={"PATH": "/usr/bin:/bin", "PYTHONNOUSERSITE": "1"},
        input=json.dumps(cfg).encode("ascii"),
        pass_fds=tuple(fd for pair in pipes.values() for fd in pair),
        capture_output=True,
        timeout=25,
    )
    if result.returncode != (42 if crash else 0):
        raise RuntimeError("Gateway failed outside expected transition")
    return dict(json.loads(result.stdout), owner=owner)
