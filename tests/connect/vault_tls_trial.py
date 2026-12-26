"""Real loopback TLS with synthetic KV v2 responses and no live credentials."""

import json
import os
import ssl
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
from unittest.mock import patch

from workplace_tls_trial import _CONFIG, _local_only

from maple.connect import ConnectError, VaultResolver


def trial(folder: Path) -> None:
    config, cert, key = (folder / name for name in ("config", "cert", "key"))
    config.write_text(_CONFIG)
    subprocess.run(
        [
            "openssl",
            "req",
            "-x509",
            "-newkey",
            "rsa:2048",
            "-nodes",
            "-days",
            "1",
            "-config",
            str(config),
            "-keyout",
            str(key),
            "-out",
            str(cert),
        ],
        check=True,
        timeout=30,
        capture_output=True,
    )
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(str(cert), str(key))
    seen = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            pass

        def do_GET(self) -> None:
            seen.append((self.path, self.headers.get("X-Vault-Token")))
            version = len(seen)
            payload = json.dumps(
                {
                    "data": {
                        "metadata": {
                            "version": version,
                            "destroyed": False,
                            "deletion_time": "",
                        },
                        "data": {"key": f"synthetic-{version}"},
                    }
                }
            ).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

    with HTTPServer(("127.0.0.1", 0), Handler) as server, patch.dict(os.environ):
        server.socket = context.wrap_socket(server.socket, server_side=True)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            resolver = VaultResolver(
                f"127.0.0.1:{server.server_port}",
                {("org", "alias"): ("kv", "app", "key")},
                lambda tenant: "fixture",
            )
            os.environ.pop("SSL_CERT_FILE", None)
            try:
                resolver("org", "alias")
            except ConnectError as exc:
                assert exc.code == "failed" and not seen
            else:
                raise AssertionError("untrusted certificate accepted")
            os.environ["SSL_CERT_FILE"] = str(cert)
            assert resolver("org", "alias") == "synthetic-1"
            assert resolver("org", "alias") == "synthetic-2"
            assert seen == [("/v1/kv/data/app", "fixture")] * 2
            print(
                "Untrusted certificate rejected before HTTP, 2 verified KV reads, rotation observed"
            )
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O")
    sys.addaudithook(_local_only)
    with TemporaryDirectory() as folder:
        trial(Path(folder))
