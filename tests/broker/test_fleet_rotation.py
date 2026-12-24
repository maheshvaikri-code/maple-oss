"""A partial trust change must leave every controlled endpoint stopped."""

from __future__ import annotations

import asyncio
import shutil
from pathlib import Path

import pytest

from maple.broker._rotation import RotationError, rotate


class _Endpoint:
    def __init__(self, port: int, events: list[str], fault: str = "") -> None:
        self.address = ("127.0.0.1", port)
        self.events = events
        self.fault = fault
        self.running = True

    async def baseline(self) -> bool:
        self.events.append("baseline")
        return self.fault != "baseline"

    async def stop(self) -> None:
        self.events.append("stop")
        self.running = False
        if self.fault == "stop":
            raise OSError("stop unconfirmed")

    async def evicted(self) -> bool:
        self.events.append("evicted")
        return not self.running and self.fault != "evicted"

    async def start_replacement(self) -> None:
        self.events.append("start")
        self.running = True
        if self.fault == "start":
            raise OSError("startup unconfirmed")

    async def retired_rejected(self) -> bool:
        self.events.append("rejected")
        if self.fault == "timeout":
            raise asyncio.TimeoutError
        if self.fault == "cancel":
            raise asyncio.CancelledError
        return self.fault != "rejected"

    async def delivered(self) -> bool:
        self.events.append("delivered")
        return self.running and self.fault != "delivered"


@pytest.mark.parametrize(
    "fault,error",
    [
        ("baseline", RotationError),
        ("stop", OSError),
        ("evicted", RotationError),
        ("start", OSError),
        ("rejected", RotationError),
        ("timeout", asyncio.TimeoutError),
        ("cancel", asyncio.CancelledError),
        ("delivered", RotationError),
    ],
)
@pytest.mark.asyncio
async def test_partial_rotation_closes_all(
    fault: str, error: type[BaseException]
) -> None:
    events: list[str] = []
    fleet = (_Endpoint(1111, events), _Endpoint(2222, events, fault))
    with pytest.raises(error):
        await rotate(fleet)
    assert not any(endpoint.running for endpoint in fleet)
    if fault in {"baseline", "stop", "evicted"}:
        assert "start" not in events
    if fault != "delivered":
        assert "delivered" not in events


@pytest.mark.asyncio
async def test_phase_barriers_and_inventory() -> None:
    events: list[str] = []
    a, b = _Endpoint(1111, events), _Endpoint(2222, events)
    for invalid in ((), (a,), (a, _Endpoint(1111, events))):
        with pytest.raises(ValueError):
            await rotate(invalid)
    assert events == []
    await rotate((a, b))
    assert events == [
        phase
        for phase in ("baseline", "stop", "evicted", "start", "rejected", "delivered")
        for _ in range(2)
    ]
    assert a.running and b.running


@pytest.mark.nats
@pytest.mark.asyncio
@pytest.mark.parametrize("stale_trust", [False, True])
async def test_live_rotation(tmp_path: Path, stale_trust: bool) -> None:
    from tools.fleet_rotation_drill import trial

    if not shutil.which("nats-server"):
        pytest.skip("requires nats-server with handshake_first")
    await trial(tmp_path, stale_trust=stale_trust)


@pytest.mark.nats
@pytest.mark.asyncio
async def test_rejection_requires_one_new_record(tmp_path: Path) -> None:
    from tools.fleet_rotation_drill import _require_rejection

    log = tmp_path / "broker.log"
    reason = "certificate signed by unknown authority\n"
    log.write_text(reason)
    asyncio.get_running_loop().call_soon(log.write_text, reason * 2)
    await _require_rejection(log, 1)
    for count in (2, 4):
        log.write_text(reason * count)
        with pytest.raises(RuntimeError, match="TLS rejection"):
            await _require_rejection(log, 2, timeout=0.02)
