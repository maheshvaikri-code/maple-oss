"""Standalone TLS check for configurable workplace readers. Synthetic data only."""

import json
import os
import ssl
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, List, Tuple
from unittest.mock import patch

from test_workplace_gateway import _PROFILES, CASES

from maple.connect import ConnectError, Gateway, workplace_reader

_CONFIG = """[req]
distinguished_name = dn
prompt = no
x509_extensions = ext
[dn]
CN=localhost
[ext]
subjectAltName = IP:127.0.0.1
basicConstraints=critical,CA:FALSE
extendedKeyUsage=serverAuth
"""


def _local_only(event: str, args: Tuple[Any, ...]) -> None:
    if event in ("socket.getaddrinfo", "socket.connect"):
        address = args[0] if event == "socket.getaddrinfo" else args[1][0]
        if address != "127.0.0.1":
            raise RuntimeError("non-loopback connection disabled")


def _trial(folder: Path) -> None:
    cert = folder / "loop.pem"
    key = folder / "loop.key"
    config = folder / "loop.cnf"
    config.write_text(_CONFIG)
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-days",
            "1",
            "-nodes",
            "-keyout",
            str(key),
            "-out",
            str(cert),
            "-config",
            str(config),
        ],
        timeout=30,
        check=True,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(cert), str(key))
    replies = {}
    targets = {}
    seen: List[Tuple[str, str]] = []
    for name, (parts, raw) in CASES.items():
        profile = _PROFILES[name]
        if not profile.host:
            path = profile.path.format(*parts)
            assert path not in replies
            replies[path] = json.dumps(dict(raw, private="synthetic-canary")).encode()
            targets[name] = path

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_GET(self) -> None:
            seen.append((self.path, self.headers["Host"]))
            body = replies[self.path]
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    assert targets
    with HTTPServer(("127.0.0.1", 0), Handler) as server, patch.dict(os.environ):
        server.socket = context.wrap_socket(server.socket, server_side=True)
        authority = f"127.0.0.1:{server.server_port}"
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            for i, (name, path) in enumerate(targets.items()):
                parts, raw = CASES[name]
                profile = _PROFILES[name]
                op = workplace_reader(name, {"target": parts}, host=authority)
                grant = ("lab", "reader", op.name)
                secret = "user:fixture" if profile.auth == "basic" else "fixture"
                events: List[Any] = []
                gw = Gateway(
                    [op],
                    [grant],
                    resolve=lambda *_: secret,
                    approve=lambda *_: True,
                    audit=lambda *args: events.append(args),
                )
                if i == 0:
                    os.environ.pop("SSL_CERT_FILE", None)
                    try:
                        gw.call(*grant, {"resource": "target"})
                    except ConnectError as error:
                        assert error.code == "failed" and not seen
                    else:
                        raise AssertionError("untrusted certificate accepted")
                    print("Untrusted certificate rejected before HTTP")
                    os.environ["SSL_CERT_FILE"] = str(cert)
                result = gw.call(*grant, {"resource": "target"})
                assert seen == [(path, authority)]
                seen.clear()
                assert result == profile.project(raw, parts)
                assert "synthetic-canary" not in repr((events, result))
                assert "fixture" not in repr(events)
            print(len(targets), "loopback HTTPS readers passed", sorted(targets))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable Python assertions")
    sys.addaudithook(_local_only)
    with TemporaryDirectory() as directory:
        _trial(Path(directory))
