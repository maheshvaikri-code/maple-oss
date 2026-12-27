"""Ephemeral loopback issuer for the Playwright child process only."""

from __future__ import annotations

import base64
import hashlib
import ipaddress
import json
import os
import secrets
import ssl
from contextlib import ExitStack
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from time import time
from urllib.parse import parse_qsl, urlencode, urlsplit

import jwt
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from tools._studio_data import StudioData
from tools._studio_directory import Directory
from tools._studio_identity import Identity


class Issuer(ThreadingHTTPServer):
    redirect = ""

    def __init__(self, path: Path) -> None:
        self.signing = rsa.generate_private_key(65537, 2048)
        self.pending: dict[str, dict[str, str]] = {}
        self.client = secrets.token_urlsafe(20)
        key = rsa.generate_private_key(65537, 2048)
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, "Studio test")])
        now = datetime.now(timezone.utc)
        cert = (
            x509.CertificateBuilder()
            .subject_name(name)
            .issuer_name(name)
            .public_key(key.public_key())
            .serial_number(x509.random_serial_number())
            .not_valid_before(now - timedelta(minutes=1))
            .not_valid_after(now + timedelta(hours=1))
            .add_extension(
                x509.SubjectAlternativeName(
                    [x509.IPAddress(ipaddress.ip_address("127.0.0.1"))]
                ),
                critical=False,
            )
            .sign(key, hashes.SHA256())
        )
        pem = serialization.Encoding.PEM
        der = key.public_key().public_bytes(
            serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo
        )
        self.pin = base64.b64encode(hashlib.sha256(der).digest()).decode()
        public = path / "issuer.pem"
        private = path / "private.pem"
        public.write_bytes(cert.public_bytes(pem))
        private.write_bytes(
            key.private_bytes(
                pem, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
            )
        )
        os.environ["SSL_CERT_FILE"] = str(public)
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.load_cert_chain(public, private)
        super().__init__(("127.0.0.1", 0), Handler)
        self.socket = ctx.wrap_socket(self.socket, server_side=True)
        self.url = f"https://127.0.0.1:{self.server_port}"

    def identity(
        self, data: StudioData, *, directory: Directory | None = None, member: str = ""
    ) -> Identity:
        settings = dict(
            issuer=self.url,
            authorization_endpoint=self.url + "/authorize",
            token_endpoint=self.url + "/token",
            client_id=self.client,
            subject="reviewer",
            public_key=self.signing.public_key()
            .public_bytes(
                serialization.Encoding.PEM,
                serialization.PublicFormat.SubjectPublicKeyInfo,
            )
            .decode(),
            kid="lab",
        )
        return Identity(
            data,
            dict(
                mode="oidc",
                role=data.role,
                operator=data._operator.user,
                tenant=data._tenant,
                workspace=data._workspace,
                settings=settings,
                **({"member": member} if directory else {}),
            ),
            directory=directory,
        )


class Handler(BaseHTTPRequestHandler):
    server: Issuer
    timeout = 5

    def log_message(self, format: str, *args: object) -> None:
        pass

    def do_GET(self) -> None:
        url = urlsplit(self.path)
        query = dict(parse_qsl(url.query))
        if (
            url.path != "/authorize"
            or not self.server.redirect
            or query.get("redirect_uri") != self.server.redirect
            or query.get("client_id") != self.server.client
            or query.get("code_challenge_method") != "S256"
            or not all(query.get(k) for k in ("nonce", "state", "code_challenge"))
        ):
            self.send_error(400)
            return
        code = secrets.token_urlsafe(32)
        self.server.pending[code] = query
        self.send_response(302)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Location",
            self.server.redirect
            + "?"
            + urlencode(dict(state=query["state"], code=code)),
        )
        self.end_headers()

    def do_POST(self) -> None:
        size = int(self.headers.get("Content-Length", "0"))
        if self.path != "/token" or not 0 < size <= 8192:
            self.send_error(400)
            return
        params = dict(parse_qsl(self.rfile.read(size).decode()))
        query = self.server.pending.pop(params.get("code", ""), None)
        challenge = (
            base64.urlsafe_b64encode(
                hashlib.sha256(params.get("code_verifier", "").encode()).digest()
            )
            .decode()
            .rstrip("=")
        )
        if (
            not query
            or params.get("client_id") != self.server.client
            or params.get("redirect_uri") != self.server.redirect
            or params.get("grant_type") != "authorization_code"
            or challenge != query["code_challenge"]
        ):
            self.send_error(400)
            return
        now = int(time())
        token = jwt.encode(
            dict(
                iss=self.server.url,
                sub="reviewer",
                aud=self.server.client,
                nonce=query["nonce"],
                amr=["mfa"],
                iat=now,
                exp=now + 60,
            ),
            self.server.signing,
            algorithm="RS256",
            headers={"kid": "lab"},
        )
        reply = json.dumps(dict(id_token=token)).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


def start(path: Path, stack: ExitStack) -> Issuer:
    server = stack.enter_context(Issuer(path))
    thread = Thread(target=server.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(server.shutdown)
    return server
