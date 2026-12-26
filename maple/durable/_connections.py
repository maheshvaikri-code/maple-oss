# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Bounded worker sessions. pg8000 requires one thread per connection."""

from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack, closing, contextmanager
from queue import Empty, LifoQueue
from threading import Lock
from typing import Any, Callable, ContextManager, Iterator

from .db import Database, DurableError

_WAIT_SECONDS = 10
_WORKER_CALLS = frozenset(
    {
        "register_agent",
        "renew_agent",
        "withdraw_agent",
        "claim_task",
        "renew_task",
        "finish_task",
    }
)


def _cleanup(close: Callable[[], None], failure: BaseException) -> None:
    """Preserve the operation's failure even if disposal also fails."""
    try:
        close()
    except DurableError as error:
        raise failure from error


class _Session(Database):
    """Only its executor thread may open, transact on, or close this session."""

    _conn: Any = None

    def _connection(self) -> ContextManager[Any]:
        if self._conn is None:
            self._conn = self.connect()
        return self._lease()

    @contextmanager
    def _lease(self) -> Iterator[Any]:
        try:
            yield self._conn
            # Only after a confirmed commit. DISCARD ALL must run outside
            # a transaction and resets settings to the startup parameters.
            self._conn.autocommit = True
            with closing(self._conn.cursor()) as cur:
                cur.execute("DISCARD ALL")
            self._conn.autocommit = False
            self._conn.notices.clear()
        except BaseException as failure:
            _cleanup(self.close, failure)
            raise

    def close(self) -> None:
        if self._conn is not None:
            from pg8000 import dbapi

            conn, self._conn = self._conn, None
            try:
                conn.close()
            except (dbapi.Error, OSError):
                raise DurableError("DATABASE_ERROR") from None


@contextmanager
def _pooled(db: Database, limit: int) -> Iterator[Database]:
    """Scope worker-only reuse to this authority, process and pool lifetime."""
    if type(limit) is not int or not 1 <= limit <= 32 or type(db) is not Database:
        raise DurableError("INVALID_POOL")

    pid = os.getpid()
    available: LifoQueue[tuple[ThreadPoolExecutor, _Session] | None] = LifoQueue(limit)
    for _ in range(limit):
        available.put_nowait(None)
    lock = Lock()
    closed = False

    class _Workers(Database):
        def call(self, name: str, *args: Any) -> Any:
            if self is not workers or os.getpid() != pid or closed:
                raise DurableError("POOL_CLOSED")
            if name not in _WORKER_CALLS:
                return super().call(name, *args)
            try:
                lane = available.get(timeout=_WAIT_SECONDS)
            except Empty:
                raise DurableError("POOL_TIMEOUT") from None
            available.task_done()
            try:
                # Serialize submission with shutdown, never with database I/O.
                with lock:
                    if closed:
                        raise DurableError("POOL_CLOSED")
                    if lane is None:
                        executor = cleanup.enter_context(ThreadPoolExecutor(1))
                        session = _Session(**vars(db))
                        cleanup.callback(_close, executor, session)
                        lane = executor, session
                    future = lane[0].submit(lane[1].call, name, *args)
            except BaseException:
                available.put_nowait(lane)
                raise
            future.add_done_callback(lambda _: available.put_nowait(lane))
            return future.result()

    workers = _Workers(**vars(db))
    with ExitStack() as cleanup:
        try:
            try:
                yield workers
            finally:
                with lock:
                    closed = True
        except BaseException as failure:
            _cleanup(cleanup.close, failure)
            raise


def _close(executor: ThreadPoolExecutor, session: _Session) -> None:
    executor.submit(session.close).result()
