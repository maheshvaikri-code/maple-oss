# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Opt-in, long-running pools of trusted durable handlers."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
from threading import Event
from typing import Any, Callable, Dict, Mapping

from ._connections import _pooled
from .db import Database, DurableError
from .worker import DurableWorker

__all__ = ["run_pool"]


def run_pool(
    db: Database,
    workspace: str,
    prefix: str,
    workflow: str,
    version: str,
    handlers: Mapping[str, Callable[[Any, Dict[str, Any], str], object]],
    *,
    size: int,
    stop: Event,
    idle_seconds: float = 1.0,
    lease_seconds: int = 15,
    connection_limit: int | None = None,
) -> None:
    """Serve until stopped, then drain admitted polls and withdraw every slot.

    connection_limit opts into 1–32 reusable worker sessions scoped to this
    invocation. None keeps a fresh connection per transaction. Session checkout
    times out after ten seconds. Reconcile uncertain outcomes before retrying.

    Give each process a distinct prefix and a fresh Event. Set it to drain
    and never clear it. Infrastructure failures also set it and propagate
    after cleanup. Handlers share memory and must bound their own execution.
    """
    if (
        type(size) is not int
        or not 1 <= size <= 32
        or not isinstance(stop, Event)
        or type(idle_seconds) not in (int, float)
        or not 0.05 <= idle_seconds <= 60
        or not isinstance(prefix, str)
        or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,125}", prefix)
    ):
        raise DurableError("INVALID_POOL")

    ready = Event()

    def serve(worker: DurableWorker) -> None:
        try:
            ready.wait()
            while not stop.is_set():
                if not worker.run_once():
                    stop.wait(idle_seconds)
        finally:
            # Wake idle siblings even when another future is awaited first.
            stop.set()

    try:
        with ExitStack() as registrations:
            if connection_limit is not None:
                # Registered first so sessions outlive final worker withdrawal.
                db = registrations.enter_context(_pooled(db, connection_limit))
            workers = []
            for slot in range(1, size + 1):
                if stop.is_set():
                    return
                worker = DurableWorker(
                    db,
                    workspace,
                    f"{prefix}-{slot}",
                    workflow,
                    version,
                    handlers,
                    lease_seconds,
                )
                workers.append(registrations.enter_context(worker))

            with ThreadPoolExecutor(
                max_workers=size, thread_name_prefix="maple"
            ) as pool:
                try:
                    futures = [pool.submit(serve, w) for w in workers]
                    ready.set()
                    for future in futures:
                        future.result()
                finally:
                    # Signal before executor shutdown waits on running polls.
                    stop.set()
                    ready.set()
    finally:
        stop.set()
