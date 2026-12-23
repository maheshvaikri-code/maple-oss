"""Restart two disposable loopback NATS server instances on one endpoint."""

from __future__ import annotations

import asyncio
import socket
import subprocess
import time
from contextlib import contextmanager
from typing import Iterator

from maple.agent.config import Config
from maple.broker.nats_broker import NATSBroker, NATSConfig
from maple.core.message import Message


@contextmanager
def _server(port: int) -> Iterator[None]:
    proc = subprocess.Popen(
        ["nats-server", "-a", "127.0.0.1", "-p", str(port)],
        stderr=subprocess.DEVNULL,
    )
    try:
        for _ in range(50):
            if proc.poll() is not None:
                raise RuntimeError("lab server failed to start")
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1) as sock:
                    if sock.recv(80).startswith(b"INFO"):
                        break
            except ConnectionRefusedError:
                time.sleep(0.05)
        else:
            raise TimeoutError("no server banner")
        yield
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=5)


async def main() -> None:
    with socket.socket() as reservation:
        reservation.bind(("127.0.0.1", 0))
        port = reservation.getsockname()[1]
    url = f"nats://127.0.0.1:{port}"
    broker = NATSBroker(
        Config(agent_id="lab", broker_url=url),
        NATSConfig(servers=[url], reconnect_time_wait=0.2, max_reconnect_attempts=30),
    )
    received: list[Message] = []
    rejected: list[Message] = []
    broker.set_undeliverable_handler(lambda _, message: rejected.append(message))
    poison = Message(message_type="PING", receiver="lab", payload={"bad": object()})
    try:
        with _server(port):
            if (await broker.connect()).is_err():
                raise RuntimeError("connection failed")
            if (await broker.subscribe("lab", received.append)).is_err():
                raise RuntimeError("subscription failed")
            client = broker.nc
            if client is None:
                raise RuntimeError("no NATS client")
            await client.flush()
        for _ in range(100):
            if not client.is_connected:
                break
            await asyncio.sleep(0.05)
        else:
            raise TimeoutError("did not disconnect")
        await broker.send(poison)
        for seq in range(3):
            await broker.send(
                Message(message_type="PING", receiver="lab", payload={"seq": seq})
            )
        if broker.get_statistics()["delivered"] or received:
            raise RuntimeError("unexpected offline delivery")
        with _server(port):
            for _ in range(160):
                if len(received) >= 3:
                    break
                await asyncio.sleep(0.05)
            await client.flush()
            if (
                rejected != [poison]
                or [m.payload["seq"] for m in received] != [0, 1, 2]
                or broker.get_statistics()["delivered"] != 3
                or broker._outbound
            ):
                raise RuntimeError("queue accounting failed")
            print(
                "one invalid message isolated, three queued messages received in order"
            )
        for _ in range(100):
            if client.is_reconnecting:
                break
            await asyncio.sleep(0.05)
        else:
            raise TimeoutError("second restart did not reach reconnect")
        await broker.disconnect()
        if not client.is_closed:
            raise RuntimeError("old client still reconnecting after shutdown")
        await broker.send(
            Message(message_type="PING", receiver="lab", payload={"seq": 3})
        )
        with _server(port):
            if (await broker.connect()).is_err() or broker.nc is None:
                raise RuntimeError("fresh connection failed")
            await broker.nc.flush()
            for _ in range(100):
                if len(received) >= 4:
                    break
                await asyncio.sleep(0.05)
            if [m.payload["seq"] for m in received] != [0, 1, 2, 3]:
                raise RuntimeError("fresh client failed to restore subscription")
            print("reconnect stopped, fresh client received the fourth message")
            await broker.disconnect()
    finally:
        if broker.running:
            await broker.disconnect()
        if broker.nc and not broker.nc.is_closed:
            await broker.nc.close()


if __name__ == "__main__":
    asyncio.run(asyncio.wait_for(main(), timeout=25))
