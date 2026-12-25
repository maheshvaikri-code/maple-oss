"""Private Observe sender. Only use ports owned by the trusted operator."""

import base64
import hashlib
import json
import re
import socket
from contextlib import closing, suppress
from http.client import HTTPConnection, HTTPException
from threading import Timer
from typing import BinaryIO, Callable

from maple.observe import Event, sign

_MAX_BATCH = 11_000
_MAX_LINE = 16_384
_MAX_ACK = 1024
_TIMEOUT_SECONDS = 5


def _unique(pairs: list[tuple[str, object]]) -> dict:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("duplicate field")
    return result


def _expire(sock: socket.socket) -> None:
    # HTTPConnection's inactivity timeout alone permits a slow trickle.
    with suppress(OSError):
        sock.shutdown(socket.SHUT_RDWR)


def _post(port: int, token: str, body: bytes) -> tuple[int, bytes]:
    headers = {
        "Content-Type": "application/json",
        "Origin": f"http://127.0.0.1:{port}",
        "Authorization": f"Bearer {token}",
    }
    conn = HTTPConnection("127.0.0.1", port, timeout=_TIMEOUT_SECONDS)
    try:
        conn.request("POST", "/api/stream", body, headers)
        deadline = Timer(_TIMEOUT_SECONDS, _expire, args=(conn.sock,))
        deadline.start()
        try:
            with closing(conn.getresponse()) as response:
                if not 200 <= response.status < 300:
                    return response.status, b""
                raw = response.read(_MAX_ACK + 1)
                if len(raw) > _MAX_ACK or response.length:
                    raise ValueError("invalid acknowledgement size")
                return response.status, raw
        finally:
            deadline.cancel()
    finally:
        conn.close()


def send(batch: bytes, token: str, ports: list[int]) -> dict:
    """Submit one signed batch. Raise ValueError on refusal or unconfirmed delivery."""
    if type(batch) is not bytes or not 1 <= len(batch) <= _MAX_BATCH:
        raise ValueError("invalid signed batch size")
    if type(token) is not str or not re.fullmatch("[a-f0-9]{64}", token):
        raise ValueError("invalid sender token")
    if (
        type(ports) is not list
        or not 1 <= len(ports) <= 2
        or any(type(p) is not int or not 1 <= p <= 65535 for p in ports)
        or len(set(ports)) != len(ports)
    ):
        raise ValueError("invalid collector ports")
    body = json.dumps({"batch": base64.b64encode(batch).decode("ascii")}).encode()
    receipt = hashlib.sha256(batch).hexdigest()
    for port in ports:
        try:
            status, raw = _post(port, token, body)
            if status == 429 or 500 <= status < 600:
                continue
            if 200 <= status < 300:
                result = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique)
                if (
                    type(result) is dict
                    and result.keys() == {"added", "receipt"}
                    and type(result["added"]) is int
                    and 0 <= result["added"] <= 1000
                    and result["receipt"] == receipt
                ):
                    return result
                continue
        except (OSError, HTTPException, ValueError, RecursionError):
            continue
        raise ValueError("collector refused batch")
    raise ValueError("collector delivery unconfirmed")


def stream(
    source: BinaryIO,
    token: str,
    ports: list[int],
    key: bytes,
    ack: Callable[[dict], None],
) -> None:
    """Sign one v1 event per line. Stop at the first invalid or unconfirmed record."""
    while True:
        try:
            line = source.readline(_MAX_LINE + 1)
            if type(line) is not bytes or len(line) > _MAX_LINE:
                raise ValueError("invalid event line")
            if not line:
                return
            event = Event.from_dict(
                json.loads(line.decode("utf-8"), object_pairs_hook=_unique)
            )
            batch = sign([event], key)
        except (OSError, ValueError, RecursionError):
            raise ValueError("cannot read or sign Observe event") from None
        ack(send(batch, token, ports))
