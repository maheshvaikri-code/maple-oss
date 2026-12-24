"""Private NATS rotation must evict existing sessions and refuse retired leaves."""

from __future__ import annotations

import asyncio
import shutil
import socket
import ssl
import subprocess
from contextlib import AsyncExitStack, contextmanager
from pathlib import Path
from time import monotonic, sleep
from typing import Iterator

import pytest

from maple.broker.secure_nats import SecureNats, broker_config
from maple.core.message import Message
from maple.error.types import SecurityError

from . import test_secure_nats as transport
from .test_secure_nats import EDGE, LINKS, issue_certs, peer, policy

secure_url = transport.secure_url


@contextmanager
def _broker(directory: Path, port: int) -> Iterator[Path]:
    server = shutil.which("nats-server")
    if not server:
        pytest.skip("requires nats-server with handshake_first")
    config = directory / "broker.conf"
    config.write_text(
        broker_config(
            LINKS,
            host="127.0.0.1",
            port=port,
            ca_file=directory / "ca.pem",
            cert_file=directory / "server.pem",
            key_file=directory / "server.key",
        )
    )
    log = directory / "nats.log"
    with log.open("xb") as output, subprocess.Popen(
        [server, "-c", str(config)], stderr=output
    ) as process:
        try:
            deadline = monotonic() + 5
            while "Server is ready" not in log.read_text():
                if process.poll() is not None or monotonic() >= deadline:
                    pytest.fail("disposable NATS startup failed")
                sleep(0.02)
            yield log
        finally:
            process.terminate()
            process.wait(timeout=5)


@pytest.mark.nats
@pytest.mark.asyncio
async def test_restart_evicts_sessions_and_rejects_retired_issuer(
    tmp_path: Path,
) -> None:
    import nats

    old, new = tmp_path / "old", tmp_path / "new"
    for directory in (old, new):
        directory.mkdir(mode=0o700)
        issue_certs(directory)
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    url = f"tls://127.0.0.1:{port}"
    ping = Message("PING", sender="alpha", receiver="beta").with_link("work")
    async with AsyncExitStack() as stack:
        with _broker(old, port):
            sender = await stack.enter_async_context(peer("alpha", old, url))
            receiver = await stack.enter_async_context(peer("beta", old, url))
            await sender.send(ping)
            assert (await receiver.receive(EDGE)).message_type == "PING"
            clients = (sender._client(), receiver._client())
            assert all(client.is_connected for client in clients)
        deadline = monotonic() + 5
        while not all(client.is_closed for client in clients):
            if monotonic() >= deadline:
                pytest.fail("retired session still open")
            await asyncio.sleep(0.02)
        with _broker(new, port) as log:
            with pytest.raises((SecurityError, RuntimeError)):
                await sender.send(ping)
            retired = SecureNats(
                "alpha",
                LINKS,
                policy(),
                url=url,
                ca_file=new / "ca.pem",
                cert_file=old / "alpha.pem",
                key_file=old / "alpha.key",
            )
            with pytest.raises((ssl.SSLError, nats.errors.Error, ConnectionError)):
                async with retired:
                    pytest.fail("retired client accepted")
            assert "certificate signed by unknown authority" in log.read_text()
            async with peer("alpha", new, url) as a, peer("beta", new, url) as b:
                await a.send(ping)
                assert (await b.receive(EDGE)).message_type == "PING"


@pytest.mark.nats
def test_lab_chain_supports_strict_verification(
    tmp_path: Path, secure_url: str
) -> None:
    """Python 3.13+ uses strict X.509 verification in the default context."""
    context = ssl.create_default_context(cafile=str(tmp_path / "ca.pem"))
    context.verify_flags |= ssl.VERIFY_X509_STRICT
    context.load_cert_chain(str(tmp_path / "alpha.pem"), str(tmp_path / "alpha.key"))
    port = int(secure_url.rsplit(":", 1)[1])
    with socket.create_connection(("127.0.0.1", port), timeout=5) as raw:
        with context.wrap_socket(raw, server_hostname="127.0.0.1") as conn:
            with conn.makefile("rb") as stream:
                assert stream.readline(4096).startswith(b"INFO ")
