"""Durable tenant-scoped audit and usage boundaries."""

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Barrier
from typing import Any

import pytest

from maple.connect import ConnectError, PostgresControlStore, SQLiteControlStore
from maple.connect.journal import OperationsJournal


@pytest.fixture
def journal(tmp_path: Path) -> OperationsJournal:
    log = OperationsJournal(SQLiteControlStore(tmp_path / "db"))
    log.initialize()
    return log


@pytest.mark.parametrize(
    "prices",
    [
        None,
        [],
        {"bad": 1},
        {"api.read": True},
        {"api.read": -1},
        {"api.read": 1.5},
        {"api.read": 2**63},
    ],
)
def test_invalid_prices(journal: OperationsJournal, prices: Any) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        journal.sink("west", prices)


@pytest.mark.parametrize(
    "index,value",
    [(0, None), (1, "a@b"), (2, "raw payload"), (3, "oops"), (3, []), (4, "r" * 129)],
)
def test_invalid_events(journal: OperationsJournal, index: int, value: Any) -> None:
    args = ["org", "actor", "admin.pause", "start", "req"]
    args[index] = value
    with pytest.raises(ConnectError, match="invalid"):
        journal.sink("west", {})(*args)
    assert journal.events("org") == []


def test_correlation(journal: OperationsJournal) -> None:
    audit = journal.sink("west", {})
    audit("org", "a", "admin.pause", "start", "r")
    before = journal.events("org")
    for region, tenant, actor, name, event in [
        ("east", "org", "a", "admin.pause", "success"),
        ("west", "other", "a", "admin.pause", "success"),
        ("west", "org", "b", "admin.pause", "start"),
        ("west", "org", "a", "admin.resume", "failed"),
    ]:
        with pytest.raises(ConnectError, match="conflict"):
            journal.sink(region, {})(tenant, actor, name, event, "r")
    assert journal.events("org") == before
    assert journal.events("other") == []
    audit("other", "a", "admin.pause", "start", "r")
    audit("other", "a", "admin.pause", "success", "r")
    assert journal.report("other")["successes"] == 1
    assert journal.report("org")["incomplete"] == 1


def test_priced_starts_and_pagination(
    journal: OperationsJournal, tmp_path: Path
) -> None:
    prices = {"api.read": 2**63 - 1}
    audit = journal.sink("west", prices)
    prices.clear()
    for request in "abcdef":
        audit("org", "a", "api.read", "start", request)
    restarted = OperationsJournal(SQLiteControlStore(tmp_path / "db"))
    restarted.initialize()
    finish = restarted.sink("west", {"api.read": 1})
    for request, event in zip(
        "abcde", ["success", "failed", "denied", "invalid", "success"]
    ):
        finish("org", "a", "api.read", event, request)
    for event in ("start", "success"):
        restarted.sink("east", {})("org", "b", "admin.pause", event, "g")
    assert journal.report("org") == dict(
        calls=7,
        successes=3,
        failed=2,
        denied=1,
        incomplete=1,
        cost_micros=2**64 - 2,
        rows=[
            dict(
                region="east",
                operation="admin.pause",
                calls=1,
                successes=1,
                failed=0,
                denied=0,
                incomplete=0,
                cost_micros=0,
            ),
            dict(
                region="west",
                operation="api.read",
                calls=6,
                successes=2,
                failed=2,
                denied=1,
                incomplete=1,
                cost_micros=2**64 - 2,
            ),
        ],
    )
    page = journal.events("org", limit=1)
    assert page == [
        dict(
            id=1,
            region="west",
            operation="api.read",
            actor="a",
            event="start",
            request_id="a",
            timestamp=page[0]["timestamp"],
        )
    ]
    assert page[0]["timestamp"] > 0
    assert page + journal.events("org", after=1) == journal.events("org")
    assert journal.events("org", after=13) == []


@pytest.mark.parametrize(
    "after,limit", [(-1, 1), (True, 1), (2**63, 1), (0, 0), (0, 501), (0, 1.0)]
)
def test_bad_page(journal: OperationsJournal, after: int, limit: int) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        journal.events("org", after=after, limit=limit)


def test_concurrent_duplicate_and_conflict(journal: OperationsJournal) -> None:
    audit = journal.sink("east", {"api.read": 9})
    barrier = Barrier(4, timeout=5)

    def record(event: str) -> str:
        barrier.wait()
        try:
            audit("org", "a", "api.read", event, "r")
        except ConnectError as exc:
            return exc.code
        return event

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert list(pool.map(record, ["start"] * 4)) == ["start"] * 4
        results = list(pool.map(record, ["success", "failed"] * 2))
    events = journal.events("org")
    assert len(events) == 2
    assert results.count("conflict") == results.count(events[1]["event"]) == 2
    assert journal.report("org")["cost_micros"] == (
        9 if events[1]["event"] == "success" else 0
    )


def test_driver_failure_redacted() -> None:
    def fail() -> None:
        raise RuntimeError("credential")

    log = OperationsJournal(PostgresControlStore(fail))
    with pytest.raises(ConnectError, match="^control_unavailable$") as error:
        log.sink("west", {})("org", "a", "admin.pause", "start", "r")
    assert error.value.__context__ is None


def test_uninitialized_and_invalid_identifiers(tmp_path: Path) -> None:
    log = OperationsJournal(SQLiteControlStore(tmp_path / "uninitialized"))
    with pytest.raises(ConnectError, match="control_unavailable"):
        log.report("org")
    with pytest.raises(ConnectError, match="invalid"):
        log.sink("bad region", {})
    with pytest.raises(ConnectError, match="invalid"):
        log.events("")
    with pytest.raises(ConnectError, match="invalid"):
        log.report("")


def test_lost_terminal_write_preserves_incomplete(
    journal: OperationsJournal, tmp_path: Path
) -> None:
    audit = journal.sink("east", {"api.read": 7})
    audit("org", "a", "api.read", "start", "r")
    store = SQLiteControlStore(tmp_path / "db")
    with store._transaction() as cur:
        cur.execute(
            """CREATE TRIGGER reject_success BEFORE INSERT ON maple_connect_journal
                    WHEN NEW.event='success' BEGIN SELECT RAISE(IGNORE); END"""
        )
    with pytest.raises(ConnectError, match="control_unavailable"):
        audit("org", "a", "api.read", "success", "r")
    assert journal.report("org")["incomplete"] == 1
    assert journal.report("org")["cost_micros"] == 0


@pytest.mark.parametrize(
    "enabled,region", [(True, "admin.resume"), (False, "admin.pause")]
)
def test_admin_regions_reserved(
    journal: OperationsJournal, enabled: bool, region: str
) -> None:
    with pytest.raises(ConnectError, match="invalid"):
        journal.sink(region, {"api.read": 10})
    audit = journal._admin_sink(enabled)
    for event in ("start", "success"):
        audit("org", "operator", "api.read", event, "request")
    row = journal.report("org")["rows"][0]
    assert row["region"] == region and row["operation"] == "api.read"
    assert row["successes"] == 1 and row["cost_micros"] == 0
