"""Launch the disposable Studio Web Fleet profile from a source checkout."""

from __future__ import annotations

import multiprocessing
import secrets
import sys
from contextlib import ExitStack, contextmanager
from multiprocessing.connection import Connection
from threading import Lock, Thread
from time import monotonic
from typing import Iterator

from fleet_access import Access
from fleet_gateway import server
from fleet_runs import Runs
from fleet_skills import registry

from maple.durable import Database
from tests.time_travel_lab import cluster

_GRANTS = {
    ("lab", "alice"): ("red", "alice", "runner"),
    ("lab", "robin"): ("red", "robin", "reviewer"),
    ("lab", "sam"): ("red", "sam", "operator"),
    ("lab", "bob"): ("blue", "bob", "runner"),
    ("lab", "jules"): ("blue", "jules", "reviewer"),
}


class Issuer:
    """Host-local handoff for pre-enrolled synthetic identities. No user claims."""

    def __init__(self) -> None:
        self._lock = Lock()
        self._codes: dict[str, tuple[str, float]] = {}

    def issue(self) -> dict[str, str]:
        codes = {actor: secrets.token_hex(32) for _, actor in _GRANTS}
        with self._lock:
            self._codes = {
                code: (actor, monotonic() + 900) for actor, code in codes.items()
            }
        return codes

    def verify(self, assertion: str) -> tuple[str, str]:
        with self._lock:
            identity = self._codes.pop(assertion, None)
        if not identity or monotonic() >= identity[1]:
            raise PermissionError
        return "lab", identity[0]


def _work(db: Database, name: str, control: Connection) -> None:
    with control:
        queues = [
            (tenant, Runs(db, registry(tenant, name))) for tenant in ("red", "blue")
        ]
        control.send("ready")
        while not control.poll(0.1):
            for tenant, queue in queues:
                try:
                    queue.advance(tenant, name)
                except RuntimeError as error:
                    if str(error) != "uncertain step held":
                        raise
                    print("Uncertain step held for inspection.", file=sys.stderr)


@contextmanager
def _worker(db: Database, name: str) -> Iterator[None]:
    ctx = multiprocessing.get_context("spawn")
    parent, child = ctx.Pipe()
    process = ctx.Process(target=_work, args=(db, name, child), daemon=True)
    with parent, child:
        process.start()
        child.close()
        try:
            if not parent.poll(15) or parent.recv() != "ready":
                raise RuntimeError("Worker did not start")
            yield
        finally:
            parent.close()
            process.join(10)
            if process.is_alive():
                process.terminate()
                process.join(5)
            if process.exitcode != 0:
                raise RuntimeError("Worker ended unexpectedly")


@contextmanager
def lab(
    *, workers: int = 2, issuer: Issuer | None = None
) -> Iterator[tuple[str, dict[str, str]]]:
    """Own all resources. Never import connection details from the environment."""
    if type(workers) is not int or not 0 <= workers <= 4:
        raise ValueError("Expected 0 to 4 workers")
    issuer = issuer or Issuer()
    with cluster() as db, ExitStack() as stack:
        Access(db).install()
        Runs(db, {}).install()
        for i in range(workers):
            stack.enter_context(_worker(db, f"worker-{i+1}"))
        listener = stack.enter_context(server(db, issuer.verify, _GRANTS))
        thread = Thread(target=listener.serve_forever, kwargs={"poll_interval": 0.1})
        thread.start()
        stack.callback(thread.join)
        stack.callback(listener.shutdown)
        yield f"http://127.0.0.1:{listener.server_port}", issuer.issue()


def main() -> None:
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise SystemExit(
            "Use a private interactive terminal for temporary access codes."
        )
    issuer = Issuer()
    with lab(issuer=issuer) as (origin, codes):
        print("MAPLE Studio · Web Fleet", origin)
        while True:
            for actor, code in codes.items():
                tenant, _, role = _GRANTS["lab", actor]
                print(tenant, actor, role, code)
            if (
                input("Enter codes for new sign-in codes or press Return to close. ")
                != "codes"
            ):
                break
            codes = issuer.issue()


if __name__ == "__main__":
    main()
