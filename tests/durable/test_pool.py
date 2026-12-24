"""Pool lifecycle tests at the worker boundary."""

from threading import Event, Thread
from typing import Any
from unittest.mock import MagicMock, Mock

import pytest

from maple.durable import Database, DurableError, pool


@pytest.fixture
def factory(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    create = MagicMock()
    monkeypatch.setattr(pool, "DurableWorker", create)
    return create


def run(stop: Any, prefix: Any = "node", **options: Any) -> None:
    pool.run_pool(
        Mock(spec=Database),
        "lab",
        prefix,
        "echo",
        "1",
        {"echo": Mock()},
        **{"size": 2, "stop": stop, **options},
    )


@pytest.mark.parametrize("size", [True, 0, -1, 33, 1.0])
def test_bad_size(factory: MagicMock, size: object) -> None:
    with pytest.raises(DurableError, match="INVALID_POOL"):
        run(Event(), size=size)
    factory.assert_not_called()


@pytest.mark.parametrize("delay", [False, 0, 0.049, 61, float("nan"), float("inf")])
def test_bad_idle(factory: MagicMock, delay: object) -> None:
    with pytest.raises(DurableError, match="INVALID_POOL"):
        run(Event(), idle_seconds=delay)
    factory.assert_not_called()


def test_cancel_before_start(factory: MagicMock) -> None:
    stop = Event()
    stop.set()
    run(stop)
    factory.assert_not_called()


def test_partial_registration(factory: MagicMock) -> None:
    first, second = MagicMock(), MagicMock()
    factory.side_effect = [first, second]
    second.__enter__.side_effect = DurableError("FORBIDDEN")
    stop = Event()
    with pytest.raises(DurableError, match="FORBIDDEN"):
        run(stop)
    assert stop.is_set()
    first.__enter__.return_value.run_once.assert_not_called()
    first.__exit__.assert_called_once()


def test_idle_then_drain(factory: MagicMock) -> None:
    stop = Event()
    worker = factory.return_value.__enter__.return_value

    def poll() -> bool:
        if worker.run_once.call_count == 1:
            return False
        stop.set()
        return True

    worker.run_once.side_effect = poll
    run(stop, size=1, idle_seconds=0.05)
    assert worker.run_once.call_count == 2
    factory.return_value.__exit__.assert_called_once()


def test_failure_drains_inflight_before_withdrawal(factory: MagicMock) -> None:
    stop, entered, finished = Event(), Event(), Event()
    first, second = MagicMock(), MagicMock()
    factory.side_effect = [first, second]

    def inflight() -> bool:
        entered.set()
        assert stop.wait(3)
        finished.set()
        return True

    def fail() -> None:
        assert entered.wait(3)
        raise DurableError("COMMIT_UNCONFIRMED")

    first.__enter__.return_value.run_once.side_effect = inflight
    second.__enter__.return_value.run_once.side_effect = fail

    def check_drain(*args: object) -> bool:
        assert finished.is_set()
        return False

    for worker in (first, second):
        worker.__exit__.side_effect = check_drain
    with pytest.raises(DurableError, match="COMMIT_UNCONFIRMED"):
        run(stop)
    assert finished.is_set()
    assert [c.args[2] for c in factory.call_args_list] == ["node-1", "node-2"]
    for worker in (first, second):
        worker.__enter__.return_value.run_once.assert_called_once()
        worker.__exit__.assert_called_once()


@pytest.mark.parametrize("prefix", ["", "a" * 126, "a/b", "a\n", None])
def test_invalid_prefix(factory: MagicMock, prefix: object) -> None:
    with pytest.raises(DurableError, match="INVALID_POOL"):
        run(Event(), prefix=prefix)
    factory.assert_not_called()


def test_interrupted_startup_withdraws_without_polling(factory: MagicMock) -> None:
    stop = Event()
    worker = factory.return_value
    worker.__enter__.side_effect = lambda *_: stop.set()
    run(stop, size=32)
    worker.__exit__.assert_called_once()
    factory.assert_called_once()


def test_invalid_stop(factory: MagicMock) -> None:
    with pytest.raises(DurableError, match="INVALID_POOL"):
        run(None)
    factory.assert_not_called()


def test_failed_thread_start_never_claims(
    factory: MagicMock, monkeypatch: pytest.MonkeyPatch
) -> None:

    first, second = MagicMock(), MagicMock()
    factory.side_effect = [first, second]
    stop, polled = Event(), Event()
    start = Thread.start

    def fail_second(thread: Thread) -> None:
        if thread.name == "maple_1":
            polled.wait(0.25)
            raise RuntimeError("thread unavailable")
        start(thread)

    first.__enter__.return_value.run_once.side_effect = polled.set
    monkeypatch.setattr(Thread, "start", fail_second)
    with pytest.raises(RuntimeError, match="thread unavailable"):
        run(stop)
    assert stop.is_set()
    assert not polled.is_set()
    for worker in (first, second):
        worker.__exit__.assert_called_once()
