# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy
# (Mahesh Vaikri)
#
# This file is part of MAPLE - Multi Agent Protocol Language Engine.
#
# MAPLE - Multi Agent Protocol Language Engine is free software: you can
# redistribute it and/or modify it under the terms of the GNU Affero General
# Public License as published by the Free Software Foundation, either version 3
# of the License, or (at your option) any later version.
# MAPLE - Multi Agent Protocol Language Engine is distributed in the hope that
# it will be useful, but WITHOUT ANY WARRANTY; without even the implied warranty
# of MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the GNU Affero
# General Public License for more details. You should have received a copy of
# the GNU Affero General Public License along with MAPLE - Multi Agent Protocol
# Language Engine. If not, see <https://www.gnu.org/licenses/>.
"""Private stop-the-fleet barrier for exclusively controlled mTLS brokers."""

from __future__ import annotations

import asyncio
from contextlib import AsyncExitStack
from typing import Protocol

from ..error.types import SecurityError


class RotationError(SecurityError):
    """The trusted controller could not establish a required postcondition."""

    def __init__(self, phase: str, address: tuple[str, int]) -> None:
        self.phase = phase
        self.address = address
        super().__init__(f"Rotation check failed during {phase} at {address}")


class Endpoint(Protocol):
    """One pinned listener under external exclusion. Stop must be idempotent."""

    address: tuple[str, int]

    async def baseline(self) -> bool: ...
    async def stop(self) -> None: ...
    async def evicted(self) -> bool: ...
    async def start_replacement(self) -> None: ...
    async def retired_rejected(self) -> bool: ...
    async def delivered(self) -> bool: ...


async def rotate(fleet: tuple[Endpoint, ...]) -> None:
    """Rotate once behind closed admission. On failure stop all, never roll back."""
    addresses = {endpoint.address for endpoint in fleet}
    if len(fleet) < 2 or len(addresses) != len(fleet):
        raise ValueError("Expected multiple distinct broker endpoints")

    async with AsyncExitStack() as abort:
        for endpoint in fleet:
            abort.push_async_callback(_stop, endpoint)
        for endpoint in fleet:
            if await asyncio.wait_for(endpoint.baseline(), 15) is not True:
                raise RotationError("baseline", endpoint.address)
        for endpoint in fleet:
            await _stop(endpoint)
        for endpoint in fleet:
            if await asyncio.wait_for(endpoint.evicted(), 10) is not True:
                raise RotationError("eviction", endpoint.address)
        for endpoint in fleet:
            await asyncio.wait_for(endpoint.start_replacement(), 10)
        for endpoint in fleet:
            if await asyncio.wait_for(endpoint.retired_rejected(), 15) is not True:
                raise RotationError("retirement", endpoint.address)
        for endpoint in fleet:
            if await asyncio.wait_for(endpoint.delivered(), 15) is not True:
                raise RotationError("delivery", endpoint.address)
        abort.pop_all()


async def _stop(endpoint: Endpoint) -> None:
    await asyncio.wait_for(endpoint.stop(), 10)
