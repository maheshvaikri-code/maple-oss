"""Private arithmetic protocol over caller-authenticated POSIX pipes."""

from __future__ import annotations

import json
import os
import secrets
import selectors
import threading
from time import monotonic
from typing import IO

from tools._studio_placement import _name
from tools._studio_slot import _validate

# Fixed source for an isolated Python interpreter. No checkout required.
SCRIPT = r"""
import json
import re
import sys

def task(pairs):
    fields = dict(pairs)
    if len(pairs) != 3 or fields.keys() != {"nonce", "skill", "value"}:
        raise ValueError
    return fields

while True:
    line = sys.stdin.buffer.readline(128)
    if not line:
        break
    if not line.endswith(b"\n"):
        sys.exit(2)
    try:
        request = json.loads(line.decode("ascii"), object_pairs_hook=task)
    except ValueError:
        sys.exit(2)
    if type(request) is not dict:
        sys.exit(2)
    nonce, skill, value = request["nonce"], request["skill"], request["value"]
    if type(nonce) is not str or not re.fullmatch("[0-9a-f]{32}", nonce):
        sys.exit(2)
    if skill not in ("square", "double") or type(value) is not int or not 0 <= value <= 999:
        sys.exit(2)
    result = value * value if skill == "square" else value + value
    reply = json.dumps({"nonce": nonce, "result": result}, separators=(",", ":"))
    sys.stdout.buffer.write(reply.encode("ascii") + b"\n")
    sys.stdout.buffer.flush()
"""


def _frame(**fields: object) -> bytes:
    return json.dumps(fields, separators=(",", ":")).encode("ascii") + b"\n"


def _ready(selector: selectors.BaseSelector, deadline: float) -> bool:
    remaining = deadline - monotonic()
    return remaining > 0 and bool(selector.select(remaining)) and monotonic() < deadline


class Channel:
    """Serialize calls on a dedicated, pinned worker's unused binary pipes.

    The caller owns the process and pipe lifetime. Both descriptors stay
    nonblocking. Only the scheduler retries, on a different channel.
    """

    def __init__(
        self, host: str, reader: IO[bytes], writer: IO[bytes], timeout: float = 3.0
    ) -> None:
        _name(host)
        if (
            type(timeout) not in (int, float)
            or not 0 < timeout <= threading.TIMEOUT_MAX
        ):
            raise ValueError("invalid channel timeout")
        self._host = host
        self._reader = reader
        self._writer = writer
        self._timeout = timeout
        self._lock = threading.Lock()
        self._broken = threading.Event()
        os.set_blocking(reader.fileno(), False)
        os.set_blocking(writer.fileno(), False)

    def __call__(self, host: str, skill: str, value: int) -> bool:
        """Reject misrouting, raise ValueError for invalid tasks, fail closed on I/O."""
        if type(host) is not str or host != self._host or self._broken.is_set():
            return False
        _validate(skill, value)
        deadline = monotonic() + self._timeout
        remaining = deadline - monotonic()
        if remaining <= 0 or not self._lock.acquire(timeout=remaining):
            self._broken.set()
            return False
        try:
            if self._broken.is_set():
                return False
            nonce = secrets.token_hex(16)
            request = _frame(nonce=nonce, skill=skill, value=value)
            result = value**2 if skill == "square" else value * 2
            expected = _frame(nonce=nonce, result=result)
            if self._exchange(request, expected, deadline):
                return True
            self._broken.set()
            return False
        except (OSError, ValueError, OverflowError):
            self._broken.set()
            return False
        finally:
            self._lock.release()

    def _exchange(self, request: bytes, expected: bytes, deadline: float) -> bool:
        reader, writer = self._reader.fileno(), self._writer.fileno()
        with selectors.DefaultSelector() as selector:
            selector.register(writer, selectors.EVENT_WRITE)
            # The single small request fits within POSIX PIPE_BUF.
            if not _ready(selector, deadline):
                return False
            if os.write(writer, request) != len(request):
                return False
            selector.unregister(writer)
            selector.register(reader, selectors.EVENT_READ)
            # Exact canonical bytes reject duplicate keys, trailing data and
            # JSON type coercions without parsing untrusted responses.
            while expected:
                if not _ready(selector, deadline):
                    return False
                chunk = os.read(reader, len(expected) + 1)
                if not chunk or not expected.startswith(chunk):
                    return False
                expected = expected[len(chunk) :]
            return monotonic() < deadline
