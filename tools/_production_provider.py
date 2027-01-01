"""Host-only admission for the serial text worker. Never cache a file key."""

from __future__ import annotations

import logging
import os
import re
from pathlib import Path
from threading import Event
from typing import MutableMapping, Protocol

from maple.autonomy.workflow import NodeHandler, NodeOutput, WorkflowContext
from maple.operations.quota import Quota
from tools._production_manifest import _read

_LOG = logging.getLogger(__name__)
_COOLDOWN_SECONDS = 30
_DAY_SECONDS = 86400


class _Request(Protocol):
    @property
    def headers(self) -> MutableMapping[str, str]: ...


def _amount(name: str) -> int:
    raw = os.environ.get(name, "")
    if not re.fullmatch(r"[1-9][0-9]{0,9}", raw) or int(raw) >= 2**31:
        raise ValueError(f"Invalid {name}")
    return int(raw)


class Admission:
    """One per serial worker. Withdraw between transitions on effect failure."""

    def __init__(self, root: Path, tenant: str, stop: Event) -> None:
        self._stop = stop
        self._tenant = tenant
        self._delay = 0
        # Pin the source at startup. Losing the file must never select another key.
        source = os.environ.get("MAPLE_MODEL_KEY_FILE")
        self._path = Path(source) if source is not None else None
        if self._path is not None and not self._path.is_absolute():
            raise ValueError("Expected an absolute key path")
        self.check()
        self._daily = None
        daily = "MAPLE_MODEL_DAILY_MICROUSD"
        reserve = "MAPLE_MODEL_ATTEMPT_MICROUSD"
        if daily in os.environ or reserve in os.environ:
            limit = _amount(daily)
            self._reserve = _amount(reserve)
            if self._reserve > limit:
                raise ValueError("Reservation exceeds daily limit")
            self._daily = Quota(root / "spend.db", {"tenant": limit}, _DAY_SECONDS)

    def _token(self) -> str:
        if self._path is None:
            value = os.environ.get("MAPLE_MODEL_KEY", "")
        else:
            value = _read(self._path).decode("ascii").removesuffix("\n")
        if not re.fullmatch(r"[!-~]{1,4096}", value):
            raise ValueError("Invalid model credential")
        return value

    def check(self) -> None:
        """Refuse registration with missing or unsafe credentials."""
        self._token()

    def authorize(self, request: _Request) -> None:
        """HTTPX request hook, after SDK formatting and before network I/O."""
        if self.is_set():
            raise ValueError("Model dispatch suspended")
        token = self._token()
        if self._daily:
            self._delay = self._daily.consume({"tenant": self._tenant}, self._reserve)
            if self._delay:
                raise ValueError("Model reservation denied")
        request.headers["Authorization"] = "Bearer " + token

    def guard(self, callback: NodeHandler) -> NodeHandler:
        """Keep the first ambiguous outcome and stop polling before another claim."""

        def invoke(ctx: WorkflowContext) -> NodeOutput:
            try:
                return callback(ctx)
            except Exception:
                self._delay = max(self._delay, _COOLDOWN_SECONDS)
                _LOG.warning("model_dispatch_suspended seconds=%d", self._delay)
                raise

        return invoke

    def is_set(self) -> bool:
        return self._stop.is_set() or self._delay > 0

    def wait(self, timeout: float) -> bool:
        return self._stop.wait(timeout)

    def resume(self) -> bool:
        """Wait outside the worker lease. Only new work can probe recovery."""
        if not self._delay or self._stop.wait(self._delay):
            return False
        self.check()
        self._delay = 0
        _LOG.info("model_dispatch_resumed")
        return True
