"""Private HTTPS notification sinks with no redirects, proxies or DNS lookup."""

from __future__ import annotations

import hashlib
import json
import socket
import ssl
from contextlib import closing, suppress
from http.client import HTTPException, HTTPSConnection
from pathlib import Path
from threading import Timer

from tools._studio_control_store import Store
from tools._studio_dispatch import Queue


class Receiver:
    def __init__(self, port: int, ca: Path, kind: str) -> None:
        if (
            type(port) is not int
            or not 1 <= port <= 65535
            or kind not in ("webhook", "chat")
        ):
            raise ValueError("Invalid loopback receiver")
        with ca.open("rb") as file:
            pem = file.read(65537)
        if len(pem) > 65536:
            raise ValueError("Expected a private lab CA")
        self._tls = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._tls.load_verify_locations(cadata=pem.decode("ascii"))
        self._port = port
        self._kind = kind
        self._binding = [port, kind, hashlib.sha256(pem).hexdigest()]

    def queue(self, path: Path, store: Store) -> Queue:
        # Never carry pending retry authority into a restored journal.
        info = store.path.stat()
        scope = json.dumps(
            [
                store._scope,
                str(store.path.resolve()),
                info.st_dev,
                info.st_ino,
                self._binding,
            ]
        )
        return Queue(path, hashlib.sha256(scope.encode()).hexdigest())

    def __call__(self, item: dict) -> None:
        payload = item
        route = "/events"
        if self._kind == "chat":
            route = "/chat"
            payload = dict(
                text="{cluster} · {code} · {status}".format(**item), id=item["id"]
            )
        headers = {"Idempotency-Key": item["id"], "Content-Type": "application/json"}
        with closing(
            HTTPSConnection("127.0.0.1", self._port, context=self._tls, timeout=3)
        ) as conn:
            conn.connect()
            sock = conn.sock
            if sock is None:
                raise OSError("Receiver unavailable")

            def expire() -> None:
                with suppress(OSError):
                    sock.shutdown(socket.SHUT_RDWR)

            timer = Timer(5, expire)
            timer.start()
            try:
                conn.request("POST", route, json.dumps(payload).encode(), headers)
                with conn.getresponse() as reply:
                    status = reply.status
            except HTTPException as exc:
                raise OSError("Invalid receiver response") from exc
            finally:
                timer.cancel()
                timer.join()
        if status in (408, 425, 429) or status >= 500:
            raise OSError("Receiver unavailable")
        if not 200 <= status < 300:
            raise ValueError("Receiver refused delivery")
