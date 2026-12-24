"""Check PostgreSQL server identity and SCRAM logins on IPv4 loopback."""

from __future__ import annotations

import ipaddress
import os
import secrets
import socket
import ssl
import tempfile
from contextlib import closing, contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterator

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

from maple.durable.db import Database, DurableError
from tools.durable_restore_drill import _command

_HOST = "127.0.0.1"


def _certificates(data: Path) -> None:
    now = datetime.now(timezone.utc)
    base = (
        x509.CertificateBuilder()
        .not_valid_before(now - timedelta(minutes=1))
        .not_valid_after(now + timedelta(minutes=15))
    )
    for label in ("trusted", "unrelated"):
        ca = ec.generate_private_key(ec.SECP256R1())
        name = x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, label)])
        cert = (
            base.subject_name(name)
            .issuer_name(name)
            .public_key(ca.public_key())
            .serial_number(x509.random_serial_number())
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), True)
            .add_extension(
                x509.KeyUsage(
                    False, False, False, False, False, True, True, False, False
                ),
                True,
            )
            .add_extension(
                x509.SubjectKeyIdentifier.from_public_key(ca.public_key()), False
            )
            .sign(ca, hashes.SHA256())
        )
        (data / f"{label}.crt").write_bytes(
            cert.public_bytes(serialization.Encoding.PEM)
        )
        if label == "trusted":
            key = ec.generate_private_key(ec.SECP256R1())
            server = (
                base.subject_name(
                    x509.Name([x509.NameAttribute(x509.NameOID.COMMON_NAME, _HOST)])
                )
                .issuer_name(name)
                .public_key(key.public_key())
                .serial_number(x509.random_serial_number())
                .add_extension(
                    x509.SubjectAlternativeName(
                        [x509.IPAddress(ipaddress.ip_address(_HOST))]
                    ),
                    False,
                )
                .add_extension(
                    x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()),
                    False,
                )
                .sign(ca, hashes.SHA256())
            )
            (data / "server.crt").write_bytes(
                server.public_bytes(serialization.Encoding.PEM)
            )
            key_file = data / "server.key"
            key_file.touch(mode=0o600, exist_ok=False)
            key_file.write_bytes(
                key.private_bytes(
                    serialization.Encoding.PEM,
                    serialization.PrivateFormat.PKCS8,
                    serialization.NoEncryption(),
                )
            )


@contextmanager
def _cluster(data: Path) -> Iterator[tuple[Database, int]]:
    with socket.socket() as probe:
        probe.bind((_HOST, 0))
        port = probe.getsockname()[1]
    _command(
        "initdb",
        "-D",
        str(data),
        "-U",
        "owner",
        "--auth-local=trust",
        "--auth-host=reject",
        "-E",
        "UTF8",
        "-c",
        "listen_addresses=127.0.0.1",
        "-c",
        "unix_socket_directories=.",
        "-c",
        f"port={port}",
    )
    if (data / "PG_VERSION").read_text().strip() != "17":
        raise RuntimeError("use PostgreSQL 17")
    _certificates(data)
    (data / "pg_hba.conf").write_text(
        "local postgres owner trust\n"
        "hostssl postgres sender,runner 127.0.0.1/32 scram-sha-256\n"
    )
    with (data / "postgresql.conf").open("a") as config:
        config.write("\nssl=on\nlog_min_error_statement=panic\n")
    ctl = ("pg_ctl", "-w", "-t", "30", "-D", str(data))
    try:
        _command(*ctl, "-l", str(data.parent / "postgres.log"), "start")
        yield Database(
            "owner", "postgres", unix_sock=str(data / f".s.PGSQL.{port}")
        ), port
    finally:
        if (data / "postmaster.pid").exists():
            _command(*ctl, "-m", "fast", "stop")


def _refuse(db: Database, label: str, codes: set[int]) -> None:
    try:
        with closing(db.connect()):
            raise RuntimeError(f"unexpected login: {label}")
    except DurableError as exc:
        if exc.code != "DATABASE_UNAVAILABLE":
            raise
        cause = exc.__context__
        if codes and (
            not isinstance(cause, ssl.SSLCertVerificationError)
            or cause.verify_code not in codes
        ):
            raise RuntimeError("expected a certificate verification failure") from None
        print(f"{label} refused: {exc.code}")


def main() -> None:
    """Create, test and stop an independent local TLS server."""
    if os.getenv("SSLKEYLOGFILE"):
        raise RuntimeError("unset SSLKEYLOGFILE before testing")
    with tempfile.TemporaryDirectory(prefix="maple-tls-", dir="/tmp") as root:
        data = Path(root) / "data"
        with _cluster(data) as (owner, port):
            sender = Database(
                "sender",
                "postgres",
                host=_HOST,
                port=port,
                ca=str(data / "trusted.crt"),
                password=secrets.token_hex(32),
            )
            runner = replace(sender, user="runner", password=secrets.token_hex(32))
            with closing(owner.connect()) as conn, closing(conn.cursor()) as cur:
                cur.execute("""
                    CREATE FUNCTION pg_temp.provision(login text, secret text)
                    RETURNS void LANGUAGE plpgsql AS $$
                    BEGIN
                      EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L', login, secret);
                    END $$""")
                for db in (sender, runner):
                    cur.execute(
                        "SELECT pg_temp.provision(%s,%s)", (db.user, db.password)
                    )
                conn.commit()
            owner.install()
            owner.grant("sender", "lab", "submitter")
            owner.grant("runner", "lab", "worker", "echo@1")
            for db in (sender, runner):
                with closing(db.connect()) as conn, closing(conn.cursor()) as cur:
                    cur.execute(
                        "SELECT session_user,ssl,version FROM pg_stat_ssl "
                        "WHERE pid=pg_backend_pid()"
                    )
                    name, enabled, version = cur.fetchone()
                    if name != db.user or not enabled:
                        raise RuntimeError("TLS session identity mismatch")
                    print(f"verified {name} {version}")
            if not sender.call("allowed", "lab", "submitter") or runner.call(
                "allowed", "lab", "submitter"
            ):
                raise RuntimeError("unexpected submitter access")
            if not runner.call("allowed", "lab", "worker", "echo@1") or sender.call(
                "allowed", "lab", "worker", "echo@1"
            ):
                raise RuntimeError("unexpected worker access")
            print("submitter and worker grants separated")
            _refuse(
                replace(sender, ca=str(data / "unrelated.crt")), "wrong CA", {20, 21}
            )
            if not all(
                ipaddress.ip_address(a[4][0]).is_loopback
                for a in socket.getaddrinfo("localhost", port)
            ):
                raise RuntimeError("localhost must resolve only to loopback")
            _refuse(replace(sender, host="localhost"), "wrong hostname", {62})
            _refuse(
                replace(sender, password=runner.password), "swapped password", set()
            )
        log = (Path(root) / "postgres.log").read_text()
        if "password authentication failed" not in log:
            raise RuntimeError("missing SCRAM rejection")
        if any(db.password and db.password in log for db in (sender, runner)):
            raise RuntimeError("credential appeared in log")
        print("SCRAM rejection confirmed, no logged passwords, server stopped")


if __name__ == "__main__":
    main()
