"""Isolated loopback TLS journal. No site configuration or external services."""

from __future__ import annotations

import ipaddress
import os
import secrets
import shutil
import socket
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Iterator

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID

from maple.durable import Database, DurableError
from tools.durable_restore_drill import _command, _server

pytestmark = pytest.mark.skipif(
    os.name != "posix"
    or sys.version_info < (3, 11)
    or not shutil.which("initdb")
    or os.geteuid() == 0,
    reason="unprivileged PostgreSQL TLS fixture required",
)


def certificate(path: Path) -> None:
    key = ec.generate_private_key(ec.SECP256R1())
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "timeline.test")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .serial_number(x509.random_serial_number())
        .public_key(key.public_key())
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
    (path / "server.crt").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    private = path / "server.key"
    private.touch(mode=0o600)
    private.write_bytes(
        key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )


@contextmanager
def network() -> Iterator[Database]:
    with TemporaryDirectory(prefix="timeline-") as tmp:
        root = Path(tmp)
        data = root / "db"
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        password = secrets.token_urlsafe(32)
        secret = root / "pw"
        secret.touch(mode=0o600)
        secret.write_text(password + "\n")
        _command(
            "initdb",
            "-D",
            str(data),
            "-U",
            "owner",
            "--auth-local=reject",
            "--auth-host=scram-sha-256",
            "--pwfile=" + str(secret),
            "-E",
            "UTF8",
            "-c",
            "listen_addresses=127.0.0.1",
            "-c",
            "unix_socket_directories=.",
            "-c",
            f"port={port}",
        )
        certificate(data)
        (data / "pg_hba.conf").write_text(
            "hostssl postgres owner 127.0.0.1/32 scram-sha-256\n"
        )
        with (data / "postgresql.conf").open("a") as conf:
            conf.write("\nssl=on\n")
        with _server(data):
            yield Database(
                "owner",
                "postgres",
                host="127.0.0.1",
                port=port,
                ca=str(data / "server.crt"),
                password=password,
            )


def test_only_trusted_network_clients() -> None:
    pytest.importorskip("pg8000")
    with network() as db:
        with db._transaction() as cur:
            cur.execute("SELECT ssl FROM pg_stat_ssl WHERE pid=pg_backend_pid()")
            assert cur.fetchone()[0] is True
        with pytest.raises(DurableError):
            replace(db, ca=None).connect()


_PEER = """
from maple.autonomy.workflow import Workflow
from maple.durable import Database
from maple.timetravel import WorkflowTimeline
import sys
def factory(model):
    graph = Workflow("double")
    def calculate(ctx):
        print("executed", flush=True)
        return {"result":ctx.state["n"]*2}
    graph.add_node("calculate",calculate).unwrap()
    graph.set_entry_point("calculate").unwrap()
    graph.add_edge("calculate").unwrap()
    return graph

timeline=WorkflowTimeline(Database.from_env(),"acme","tester",role="runner")
timeline.register("double","v1",factory,editable=("n",))
uid,digest=sys.argv[1:]
try:
    child=timeline.fork(uid,digest,0,{"n":9},key="shared")
except RuntimeError:
    if not timeline.lookup("shared")["id"]:
        raise
else:
    print(child["id"])
"""


def test_two_processes_one_execution_over_tls() -> None:
    pytest.importorskip("pg8000")
    from maple.autonomy.workflow import Workflow
    from maple.timetravel import WorkflowTimeline

    def factory(model: str) -> Workflow:
        graph = Workflow("double")
        graph.add_node("calculate", lambda ctx: {"result": ctx.state["n"] * 2}).unwrap()
        graph.set_entry_point("calculate").unwrap()
        graph.add_edge("calculate").unwrap()
        return graph

    with network() as db:
        WorkflowTimeline(db, "acme", "ops", role="archivist").install()
        client = WorkflowTimeline(db, "acme", "tester", role="runner")
        client.register("double", "v1", factory, editable=("n",))
        original = client.run("double", {"n": 3}, key="start")
        assert db.ca and db.host and db.password
        env = {
            key: os.environ[key] for key in ("PATH", "PYTHONPATH") if key in os.environ
        }
        env.update(
            MAPLE_PG_HOST=db.host,
            MAPLE_PG_PORT=str(db.port),
            MAPLE_PG_USER=db.user,
            MAPLE_PG_DATABASE=db.database,
            MAPLE_PG_PASSWORD=db.password,
            MAPLE_PG_CA=db.ca,
        )
        cmd = [sys.executable, "-c", _PEER, original["id"], original["digest"]]
        with subprocess.Popen(
            cmd, env=env, stdout=subprocess.PIPE, text=True
        ) as a, subprocess.Popen(cmd, env=env, stdout=subprocess.PIPE, text=True) as b:
            try:
                lines = (
                    a.communicate(timeout=25)[0].splitlines()
                    + b.communicate(timeout=25)[0].splitlines()
                )
            finally:
                for proc in (a, b):
                    if proc.poll() is None:
                        proc.kill()
            assert a.returncode == b.returncode == 0
        assert lines.count("executed") == 1
        reader = WorkflowTimeline(replace(db), "acme", "observer")
        assert len(reader.history()) == 2
        uid = reader.lookup("shared")["id"]
        assert uid in lines
        assert reader.replay(uid, 1)["state"]["result"] == 18
        assert reader.get(original["id"]) == original
