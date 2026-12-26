"""Five-minute, synthetic loopback console. Each launch grants one local demo role."""

import argparse
import base64
import hashlib
import socket
import ssl
import subprocess
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Callable, Dict, List, Tuple
from wsgiref.simple_server import WSGIRequestHandler, WSGIServer

import jwt
from cryptography import x509
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from maple.connect import (
    ConnectError,
    ConnectorCatalog,
    ConnectorRelease,
    DistributedConnectorManager,
    Federation,
    Operation,
    OperationsConsole,
    OperationsJournal,
    RegionalRouter,
    SQLiteControlStore,
)

_ISSUER = "https://fixture.example.invalid"


def fixture(root: Path, origin: str, role: str) -> Callable[..., List[bytes]]:
    store = SQLiteControlStore(root / "lab.db")
    store.initialize()
    journal = OperationsJournal(store)
    journal.initialize()

    def read(*args: Any) -> bool:
        return True

    def fault(*args: Any) -> None:
        raise RuntimeError

    releases = [
        ConnectorRelease(
            Operation(
                name,
                "Synthetic operation",
                ("resource",),
                fault if i == 1 else read,
                approval=False,
            ),
            "1.0.0",
            "lab-v1",
            True,
        )
        for i, name in enumerate(
            (
                "billing.read",
                "calendar.sync",
                "orders.read",
                "pipeline.check",
                "support.route",
                "warehouse.read",
            )
        )
    ]
    catalog = ConnectorCatalog(releases)
    prices = {item.operation.name: 1000 * (i + 1) for i, item in enumerate(releases)}
    workers = {
        region: DistributedConnectorManager(
            "lab", store, audit=journal.sink(region, prices)
        )
        for region in ("east", "west")
    }
    router = RegionalRouter("lab", store, workers, lambda region: True)
    version = router.configure(["east", "west"])
    for i, item in enumerate(releases):
        name = item.operation.name
        catalog.install(
            workers["east"],
            name,
            item.version,
            {"agent": {"resource": ["fixture"]}},
            enabled=i != 4,
        )
        catalog.attach(workers["west"], name, item.version)
        if i == 3:
            router.configure(["west", "east"], expected=version)
        for _ in range(i + 1):
            try:
                router.call("agent", name, {"resource": "fixture"})
            except ConnectError as exc:
                if (i, exc.code) not in ((1, "failed"), (4, "denied")):
                    raise
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    federation = Federation(
        "lab-console",
        {(_ISSUER, "lab"): key.public_key()},
        {(_ISSUER, "fixture", "lab"): ("demo", role)},
    )
    app = OperationsConsole(workers["east"], router, journal, federation, origin=origin)
    now = int(time.time())
    token = jwt.encode(
        dict(
            iss=_ISSUER,
            aud="lab-console",
            sub="fixture",
            tenant="lab",
            iat=now,
            nbf=now,
            exp=now + 300,
        ),
        key,
        algorithm="RS256",
        headers={"kid": "lab", "typ": "at+jwt"},
    )

    def demo(env: Dict[str, Any], start: Callable[..., Any]) -> List[bytes]:
        env["maple.token"] = token
        return app(env, start)

    return demo


class _LabServer(WSGIServer):
    context: ssl.SSLContext

    def get_request(self) -> Tuple[socket.socket, Any]:
        client, address = super().get_request()
        client.settimeout(4)
        try:
            return self.context.wrap_socket(client, server_side=True), address
        except Exception:
            client.close()
            raise


class _Quiet(WSGIRequestHandler):
    def log_message(self, format: str, *args: Any) -> None:
        pass


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=["operator", "viewer", "auditor"])
    args = parser.parse_args()
    with TemporaryDirectory() as folder, _LabServer(("127.0.0.1", 0), _Quiet) as server:
        root = Path(folder)
        config, cert, key = (root / name for name in ("config", "cert", "key"))
        config.write_text(
            "[req]\ndistinguished_name=dn\nprompt=no\nx509_extensions=ext\n"
            "[dn]\nCN=localhost\n[ext]\nsubjectAltName=IP:127.0.0.1\n"
            "basicConstraints=critical,CA:FALSE\nextendedKeyUsage=serverAuth\n"
        )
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
        server.base_environ["HTTPS"] = "on"
        server.context = context
        origin = f"https://127.0.0.1:{server.server_port}"
        server.set_app(fixture(root, origin, args.role))
        public = x509.load_pem_x509_certificate(cert.read_bytes()).public_key()
        der = public.public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        print(
            origin,
            base64.b64encode(hashlib.sha256(der).digest()).decode(),
            args.role,
            flush=True,
        )
        deadline = time.monotonic() + 300
        server.timeout = 1
        try:
            while time.monotonic() < deadline:
                server.handle_request()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
