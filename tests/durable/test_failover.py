"""One authorization per independently controlled writer pair."""

from __future__ import annotations

from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from maple.durable import Database, DurableError, _failover
from maple.durable._failover import Controller, Position
from maple.durable.readiness import PromotionReport

_TOKEN = "7" * 32
_TARGET = Position(21, 1, 123)
_ID = "29becf93-7d96-4579-a17a-804ec9d69afd"


@dataclass
class Pair:
    candidate: Database = Database("owner", "postgres")
    source: Position = _TARGET
    standby: Position = _TARGET
    fenced: bool = False
    ambiguous: bool = False
    confirmed: bool = True
    stops: int = 0
    promotions: int = 0

    def current(self) -> Position:
        return self.source

    def fence(self) -> None:
        self.stops += 1
        self.fenced = True

    def held(self) -> bool:
        return self.fenced

    def replay(self) -> Position:
        return self.standby

    def promote(self) -> None:
        assert self.fenced
        self.promotions += 1
        if self.ambiguous:
            raise TimeoutError

    def verify(self) -> bool:
        return self.confirmed


@pytest.fixture
def controller(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Controller:
    if not _failover._POSIX:
        pytest.skip("controller requires POSIX ownership and directory sync")

    def report(db: Database, **kwargs: object) -> PromotionReport:
        assert kwargs == dict(
            writer_fenced=True,
            dispatch_stopped=True,
            receipt_ids=(_ID,),
            required_lsn="0/7B",
        )
        return PromotionReport("0/7B", "0/7B", 1, ())

    monkeypatch.setattr(_failover, "promotion_report", report)
    return Controller(tmp_path, _TOKEN, _TARGET, (_ID,))


def test_stale_then_success_then_replay(controller: Controller) -> None:
    pair = Pair()
    with pytest.raises(DurableError, match="STALE"):
        controller.run("6" * 32, pair)
    assert pair.stops == 0
    controller.run(_TOKEN, pair)
    with pytest.raises(DurableError, match="CONSUMED"):
        replace(controller, token="8" * 32).run("8" * 32, pair)
    assert pair.stops == pair.promotions == 1


@pytest.mark.parametrize(
    "observed",
    [
        Position(22, 1, 123),
        Position(21, 2, 123),
        Position(21, 1, 122),
        Position(21, 1, 124),
    ],
)
def test_stale_source(controller: Controller, observed: Position) -> None:
    pair = Pair(source=observed)
    with pytest.raises(DurableError, match="STALE"):
        controller.run(_TOKEN, pair)
    assert pair.stops == pair.promotions == 0


@pytest.mark.parametrize(
    "observed", [Position(22, 1, 123), Position(21, 2, 123), Position(21, 1, 122)]
)
def test_wrong_candidate(controller: Controller, observed: Position) -> None:
    pair = Pair(standby=observed)
    with pytest.raises(DurableError, match="REPLAY"):
        controller.run(_TOKEN, pair)
    assert pair.promotions == 0


def test_concurrent_and_lost_exclusion(
    controller: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    pair = Pair()
    competitor = Pair()

    def replay() -> Position:
        with pytest.raises(DurableError, match="CONSUMED"):
            replace(controller).run(_TOKEN, competitor)
        pair.fenced = False
        return _TARGET

    monkeypatch.setattr(pair, "replay", replay)
    with pytest.raises(DurableError, match="FENCE"):
        controller.run(_TOKEN, pair)
    assert competitor.stops == pair.promotions == 0


def test_no_fence(controller: Controller, monkeypatch: pytest.MonkeyPatch) -> None:
    pair = Pair()
    monkeypatch.setattr(pair, "fence", lambda: None)
    with pytest.raises(DurableError, match="FENCE"):
        controller.run(_TOKEN, pair)
    assert pair.promotions == 0


def test_receipt_difference(
    controller: Controller, monkeypatch: pytest.MonkeyPatch
) -> None:
    pair = Pair()
    monkeypatch.setattr(
        _failover,
        "promotion_report",
        lambda *a, **kw: PromotionReport(None, None, 1, ("LEDGER_MISMATCH",)),
    )
    with pytest.raises(DurableError, match="BLOCKED"):
        controller.run(_TOKEN, pair)
    assert pair.promotions == 0


@pytest.mark.parametrize("uncertain", [True, False])
def test_ambiguous_never_retries(controller: Controller, uncertain: bool) -> None:
    pair = Pair(ambiguous=uncertain, confirmed=False)
    with pytest.raises(TimeoutError if uncertain else DurableError):
        controller.run(_TOKEN, pair)
    with pytest.raises(DurableError, match="CONSUMED"):
        replace(controller).run(_TOKEN, pair)
    assert pair.fenced and pair.promotions == 1


def test_untrusted_directory_or_empty_ledger_never_stops_writer(
    controller: Controller,
) -> None:
    pair = Pair()
    with pytest.raises(DurableError, match="INVALID_LEDGER"):
        replace(controller, receipt_ids=()).run(_TOKEN, pair)
    controller.authority.chmod(0o750)
    with pytest.raises(DurableError, match="UNSAFE_AUTHORITY"):
        controller.run(_TOKEN, pair)
    assert pair.stops == pair.promotions == 0


@pytest.mark.parametrize("position", [0, -1, True, 2**64])
def test_invalid_wal(position: int) -> None:
    with pytest.raises(DurableError, match="INVALID_WATERMARK"):
        Position(1, 1, position)


@pytest.mark.parametrize(
    "ids",
    [(_ID, _ID), ("bad",), (_ID,) * 100001],
    ids=["duplicate", "invalid", "large"],
)
def test_bad_ledger_before_claim(controller: Controller, ids: tuple[str, ...]) -> None:
    pair = Pair()
    with pytest.raises(DurableError, match="INVALID_LEDGER"):
        replace(controller, receipt_ids=ids).run(_TOKEN, pair)
    assert not (controller.authority / "attempted").exists()
    assert pair.stops == pair.promotions == 0


def test_unsupported_platform(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_failover, "_POSIX", False)
    pair = Pair()
    with pytest.raises(DurableError, match="UNSAFE_AUTHORITY"):
        Controller(tmp_path, _TOKEN, _TARGET, (_ID,)).run(_TOKEN, pair)
    assert not (tmp_path / "attempted").exists()
    assert pair.stops == pair.promotions == 0
