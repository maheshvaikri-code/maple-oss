# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Observe admission and settlement against real private files."""

from __future__ import annotations

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from threading import Barrier

import pytest

from maple.observe import _spend
from maple.observe._spend import Budget
from maple.observe.contract import Event, RateCard, usage
from maple.observe.ledger import Ledger

REQUEST = Event(
    "tenant", "p", "one", "t", 10, "model", "ok", "a", model="m", workflow="w"
)
NEXT = replace(REQUEST, event_id="two")
CARD = RateCard("v1", 5, 8, 1, 9)
BILLED = usage(REQUEST, 3, 1, cached_tokens=1, rates=CARD)
MAX = 2**63 - 1


def budget(path: Path) -> Budget:
    return Budget(path, "tenant", period="dec", limit_nusd=100)


def test_platform(tmp_path: Path) -> None:
    if os.name == "posix":
        assert budget(tmp_path / "db").snapshot()["available_nusd"] == 100
    else:
        with pytest.raises(ValueError, match="POSIX"):
            budget(tmp_path / "db")


@pytest.fixture
def db(tmp_path: Path) -> Path:
    if os.name != "posix":
        pytest.skip("requires POSIX private storage")
    return tmp_path / "db"


def test_unknown_outcome_held_until_exact_settlement(db: Path) -> None:
    assert budget(db).reserve(REQUEST, rates=CARD, maximum_nusd=100)
    reopened = budget(db)
    before = db.read_bytes()
    assert not reopened.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    with pytest.raises(ValueError):
        reopened.reserve(NEXT, rates=CARD, maximum_nusd=1)
    for event in (
        REQUEST,
        usage(REQUEST, 1, 1),
        replace(BILLED, event_id="two"),
        replace(BILLED, rate_id="other"),
        replace(BILLED, input_rate=0),
        replace(BILLED, tenant="foreign"),
        replace(BILLED, agent="other"),
        replace(BILLED, trace_id="other"),
        replace(BILLED, workflow="other"),
        replace(BILLED, producer="other"),
        replace(BILLED, model="other"),
    ):
        with pytest.raises(ValueError):
            reopened.settle(event)
    assert db.read_bytes() == before
    assert reopened.snapshot()["held_nusd"] == 100
    result = replace(BILLED, status="error", duration_ms=3, timestamp_ms=15)
    assert reopened.settle(result)
    assert not budget(db).settle(result)
    with pytest.raises(ValueError):
        reopened.settle(BILLED)
    assert not reopened.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    assert reopened.reserve(NEXT, rates=CARD, maximum_nusd=81)
    assert reopened.snapshot() == dict(
        limit_nusd=100,
        held_nusd=81,
        spent_nusd=19,
        available_nusd=0,
        pending=1,
        settled=1,
        overages=0,
    )


def test_invalid_reservations_cannot_alter_state(db: Path) -> None:
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=10)
    before = db.read_bytes()
    for maximum in (True, 0, -1, MAX + 1, 11):
        with pytest.raises(ValueError):
            journal.reserve(REQUEST, rates=CARD, maximum_nusd=maximum)
    for event in (
        replace(NEXT, tenant="foreign"),
        replace(NEXT, kind="agent"),
        replace(NEXT, rate_id="r"),
        usage(NEXT, 0, 0),
        replace(REQUEST, timestamp_ms=11),
    ):
        with pytest.raises(ValueError):
            journal.reserve(event, rates=CARD, maximum_nusd=10)
    with pytest.raises(ValueError):
        journal.reserve(REQUEST, rates=replace(CARD, input_rate=1), maximum_nusd=10)
    assert db.read_bytes() == before


def test_overage_latches_even_with_funds_and_allows_settlement(db: Path) -> None:
    journal = budget(db)
    for event in (REQUEST, NEXT):
        assert journal.reserve(event, rates=CARD, maximum_nusd=10)
    assert journal.settle(BILLED)
    assert budget(db).settle(usage(NEXT, 0, 0, rates=CARD))
    assert journal.snapshot() == dict(
        limit_nusd=100,
        held_nusd=0,
        spent_nusd=19,
        available_nusd=0,
        pending=0,
        settled=2,
        overages=1,
    )
    with pytest.raises(ValueError):
        budget(db).reserve(
            replace(NEXT, producer="another"), rates=CARD, maximum_nusd=1
        )


def test_charge_and_total_beyond_sqlite_integer_range(db: Path) -> None:
    journal = budget(db)
    rates = RateCard("big", MAX, MAX, 0, 0)
    for event in (REQUEST, NEXT):
        assert journal.reserve(event, rates=rates, maximum_nusd=1)
    for event in (REQUEST, NEXT):
        assert journal.settle(usage(event, MAX, MAX, rates=rates))
    assert budget(db).snapshot()["spent_nusd"] == 4 * MAX * MAX


def test_race_for_last_hold_and_settlement(db: Path) -> None:
    barrier = Barrier(8, timeout=10)

    def admit(index: int) -> bool:
        barrier.wait()
        try:
            return budget(db).reserve(
                replace(REQUEST, event_id=str(index)), rates=CARD, maximum_nusd=100
            )
        except ValueError as exc:
            assert "exhausted" in str(exc)
            return False

    with ThreadPoolExecutor(8) as pool:
        winners = list(pool.map(admit, range(8)))
        assert sum(winners) == 1
        result = replace(BILLED, event_id=str(winners.index(True)))
        assert sum(pool.map(budget(db).settle, [result] * 8)) == 1
    assert budget(db).snapshot()["available_nusd"] == 81


def test_row_limit_never_evicts_history(
    db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_spend, "_MAX_ROWS", 1)
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=20)
    assert journal.settle(BILLED)
    with pytest.raises(ValueError):
        journal.reserve(NEXT, rates=CARD, maximum_nusd=10)
    assert not journal.settle(BILLED)


def test_storage_binding_and_permissions(db: Path) -> None:
    journal = budget(db)
    assert db.stat().st_mode & 0o777 == 0o600
    alias = db.with_name("alias")
    alias.symlink_to(db)
    with pytest.raises(ValueError):
        budget(alias)
    for tenant, period, limit in (
        ("other", "dec", 100),
        ("tenant", "nov", 100),
        ("tenant", "dec", 101),
    ):
        with pytest.raises(ValueError):
            Budget(db, tenant, period=period, limit_nusd=limit)
    with pytest.raises(ValueError):
        Ledger(db, "tenant")
    db.chmod(0o644)
    with pytest.raises(ValueError):
        journal.snapshot()
    db.chmod(0o600)
    db.parent.chmod(0o755)
    with pytest.raises(ValueError):
        journal.reserve(REQUEST, rates=CARD, maximum_nusd=50)


@pytest.mark.parametrize(
    "sql",
    [
        "PRAGMA user_version=5",
        "UPDATE metadata SET held=0",
        "UPDATE metadata SET spent='private'",
        "DELETE FROM metadata",
        "UPDATE metadata SET tenant='other'",
        "CREATE TABLE alien (x TEXT)",
        "CREATE TRIGGER t BEFORE UPDATE ON metadata BEGIN SELECT RAISE(IGNORE); END",
    ],
)
def test_corruption_blocks_admission(db: Path, sql: str) -> None:
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(sql)
    before = db.read_bytes()
    with pytest.raises(ValueError):
        journal.reserve(NEXT, rates=CARD, maximum_nusd=50)
    assert db.read_bytes() == before


def test_interrupted_transaction_never_grants_or_refunds(
    db: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    journal = budget(db)

    def fail(*args: object) -> None:
        raise sqlite3.OperationalError("private")

    with monkeypatch.context() as patch:
        patch.setattr(journal, "_save", fail)
        with pytest.raises(ValueError, match="storage unavailable"):
            journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    with monkeypatch.context() as patch:
        patch.setattr(journal, "_save", fail)
        with pytest.raises(ValueError, match="storage unavailable"):
            journal.settle(BILLED)
    assert budget(db).snapshot()["held_nusd"] == 100
    assert journal.settle(BILLED)


def test_empty_or_unrelated_file_never_initialized(db: Path) -> None:
    db.touch(mode=0o600)
    with pytest.raises(ValueError):
        budget(db)
    assert db.read_bytes() == b""
    unrelated = db.with_name("unrelated")
    Ledger(unrelated, "tenant")
    before = unrelated.read_bytes()
    with pytest.raises(ValueError):
        budget(unrelated)
    assert unrelated.read_bytes() == before


def test_bad_configuration_creates_nothing(db: Path) -> None:
    for period, limit in (
        ("new", True),
        ("new", -1),
        ("new", MAX + 1),
        ("", 1),
        ("../", 1),
    ):
        with pytest.raises(ValueError):
            Budget(db, "tenant", period=period, limit_nusd=limit)
    assert not db.exists()


def test_changed_hold_cannot_release_another_calls_funds(db: Path) -> None:
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=20)
    assert journal.reserve(NEXT, rates=CARD, maximum_nusd=80)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("UPDATE reservations SET maximum=100 WHERE event_id='one'")
    with pytest.raises(ValueError):
        journal.settle(BILLED)
    assert journal.snapshot()["held_nusd"] == 100
    assert journal.snapshot()["available_nusd"] == 0


def test_denied_request_cannot_be_admitted(db: Path) -> None:
    journal = budget(db)
    with pytest.raises(ValueError):
        journal.reserve(replace(REQUEST, status="denied"), rates=CARD, maximum_nusd=10)
    assert journal.snapshot()["pending"] == 0


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE reservations SET result=NULL WHERE result IS NOT NULL",
        "DELETE FROM reservations WHERE result IS NOT NULL",
        "UPDATE reservations SET request='changed' WHERE result IS NOT NULL",
    ],
)
def test_damaged_settlement_cannot_be_replayed(db: Path, change: str) -> None:
    journal = budget(db)
    zero = usage(REQUEST, 0, 0, rates=CARD)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    assert journal.settle(zero)
    assert journal.reserve(NEXT, rates=CARD, maximum_nusd=100)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute(change)
    before = db.read_bytes()
    with pytest.raises(ValueError):
        journal.settle(zero)
    with pytest.raises(ValueError):
        journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    with pytest.raises(ValueError):
        journal.reserve(replace(REQUEST, event_id="third"), rates=CARD, maximum_nusd=1)
    assert db.read_bytes() == before


def test_lost_settled_row_cannot_authorize_new_dispatch(db: Path) -> None:
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)
    assert journal.settle(usage(REQUEST, 0, 0, rates=CARD))
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("DELETE FROM reservations")
    with pytest.raises(ValueError):
        journal.reserve(REQUEST, rates=CARD, maximum_nusd=100)


@pytest.mark.parametrize("change", ["event_id='ond'", "producer='q'"])
def test_lost_identity_cannot_authorize_new_dispatch(db: Path, change: str) -> None:
    journal = budget(db)
    assert journal.reserve(REQUEST, rates=CARD, maximum_nusd=50)
    assert journal.settle(BILLED)
    with closing(sqlite3.connect(db)) as conn, conn:
        conn.execute("UPDATE reservations SET " + change)
    before = db.read_bytes()
    with pytest.raises(ValueError):
        budget(db).reserve(REQUEST, rates=CARD, maximum_nusd=50)
    assert db.read_bytes() == before
