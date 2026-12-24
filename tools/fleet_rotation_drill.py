"""Rotate two disposable loopback mTLS NATS brokers, including a faulty cutover."""

from __future__ import annotations

import asyncio
import os
import shutil
import socket
import ssl
import tempfile
from contextlib import AsyncExitStack
from pathlib import Path

import nats

from maple.broker._rotation import RotationError, rotate
from maple.broker.secure_nats import SecureNats, broker_config
from maple.core.message import Message
from tests.broker.test_secure_nats import EDGE, LINKS, issue_certs, peer, policy

_HOST = "127.0.0.1"


async def _ping(sender: SecureNats, receiver: SecureNats) -> bool:
    msg = Message("PING", sender="alpha", receiver="beta").with_link("work")
    await sender.send(msg)
    return (await receiver.receive(EDGE)).to_dict() == msg.to_dict()


_REASON = "certificate signed by unknown authority"


async def _require_rejection(log: Path, before: int, *, timeout: float = 1.0) -> None:
    """Client disconnect can precede the broker log write. Never retry a login."""
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while True:
        count = log.read_text().count(_REASON)
        if count == before + 1:
            return
        if count != before or loop.time() >= deadline:
            raise RuntimeError(f"Missing or ambiguous TLS rejection in {log.name}")
        await asyncio.sleep(0.01)


class _Broker:
    def __init__(
        self, server: str, root: Path, stack: AsyncExitStack, stale: bool
    ) -> None:
        self.server, self.root, self.stack = server, root, stack
        self.old, self.new = root / "old", root / "new"
        self.stale = stale
        self.process: asyncio.subprocess.Process | None = None
        with socket.socket() as probe:
            probe.bind((_HOST, 0))
            self.address = (_HOST, probe.getsockname()[1])
        self.url = f"tls://{_HOST}:{self.address[1]}"
        self.log = root / f"{self.address[1]}.log"

    async def _start(self, directory: Path, ca_file: Path) -> None:
        config = self.root / f"{self.address[1]}.conf"
        config.write_text(
            broker_config(
                LINKS,
                host=_HOST,
                port=self.address[1],
                ca_file=ca_file,
                cert_file=directory / "server.pem",
                key_file=directory / "server.key",
            )
        )
        with self.log.open("wb") as output:
            self.process = await asyncio.create_subprocess_exec(
                self.server, "-c", str(config), stderr=output
            )
        while "Server is ready" not in self.log.read_text():
            if self.process.returncode is not None:
                raise RuntimeError(f"Startup failed at {self.address}")
            await asyncio.sleep(0.02)

    async def baseline(self) -> bool:
        a = await self.stack.enter_async_context(peer("alpha", self.old, self.url))
        b = await self.stack.enter_async_context(peer("beta", self.old, self.url))
        self.sessions = (a._client(), b._client())
        return await _ping(a, b)

    async def stop(self) -> None:
        if self.process is None or self.process.returncode is not None:
            return
        self.process.terminate()
        try:
            await asyncio.wait_for(self.process.wait(), 4)
        except asyncio.TimeoutError:
            self.process.kill()
            await asyncio.wait_for(self.process.wait(), 4)
            raise

    async def evicted(self) -> bool:
        while not all(client.is_closed for client in self.sessions):
            await asyncio.sleep(0.02)
        return self.process is not None and self.process.returncode is not None

    async def start_replacement(self) -> None:
        trust = self.new / "ca.pem"
        if self.stale:
            bundle = self.root / "mixed.pem"
            bundle.write_bytes(trust.read_bytes() + (self.old / "ca.pem").read_bytes())
            trust = bundle
        await self._start(self.new, trust)

    async def retired_rejected(self) -> bool:
        # Require a new server-side rejection per leaf on this isolated listener.
        for name in ("alpha", "beta"):
            before = self.log.read_text().count(_REASON)
            retired = SecureNats(
                name,
                LINKS,
                policy(),
                url=self.url,
                ca_file=self.new / "ca.pem",
                cert_file=self.old / f"{name}.pem",
                key_file=self.old / f"{name}.key",
            )
            try:
                async with retired:
                    return False
            except (ssl.SSLError, nats.errors.Error, ConnectionError):
                await _require_rejection(self.log, before)
        return True

    async def delivered(self) -> bool:
        async with peer("alpha", self.new, self.url) as a, peer(
            "beta", self.new, self.url
        ) as b:
            return await _ping(a, b)


async def trial(root: Path, *, stale_trust: bool) -> None:
    """Exercise a full cutover or inject one stale client trust store."""
    if os.getenv("SSLKEYLOGFILE"):
        raise RuntimeError("Unset SSLKEYLOGFILE before running the drill")
    server = shutil.which("nats-server")
    if not server:
        raise RuntimeError("Install nats-server with handshake_first support")
    for label in ("old", "new"):
        directory = root / label
        directory.mkdir(mode=0o700)
        issue_certs(directory)
        for key in directory.glob("*.key"):
            key.chmod(0o600)
    async with AsyncExitStack() as stack:
        fleet = []
        for stale in (False, stale_trust):
            broker = _Broker(server, root, stack, stale)
            fleet.append(broker)
            stack.push_async_callback(broker.stop)
            await asyncio.wait_for(broker._start(broker.old, broker.old / "ca.pem"), 10)
        try:
            await rotate(tuple(fleet))
        except RotationError as exc:
            if (
                not stale_trust
                or exc.phase != "retirement"
                or exc.address != fleet[1].address
            ):
                raise
            if any(b.process is None or b.process.returncode is None for b in fleet):
                raise RuntimeError("Partial rotation left a listener running") from exc
            print("stale trust on broker 2 detected, both brokers stopped")
        else:
            if stale_trust:
                raise RuntimeError("Partial rotation passed unexpectedly")
            print(
                "2 brokers rotated, 4 sessions evicted, "
                "4 retired logins rejected, 2 fresh deliveries"
            )


async def main() -> None:
    """Run each scenario with unrelated issuers and private scratch files."""
    for stale in (False, True):
        with tempfile.TemporaryDirectory(prefix="maple-fleet-") as directory:
            await trial(Path(directory), stale_trust=stale)


if __name__ == "__main__":
    asyncio.run(main())
