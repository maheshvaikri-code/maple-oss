# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Single-use synchronous Agent bridge for the isolated ADR-185 trust domain."""

from __future__ import annotations

import asyncio
import logging
import threading
from concurrent.futures import CancelledError, Future
from concurrent.futures import TimeoutError as FutureTimeout
from copy import copy
from typing import TYPE_CHECKING, Any, Callable, Coroutine, TypeVar

from ..core.message import Message
from ..discovery.registry import AgentRegistry
from ..durable.db import DurableError
from ..durable.registry import Registry, _route_live
from ..error.types import SecurityError
from .contract import BrokerCapabilities
from .secure_nats import Link, SecureNats

if TYPE_CHECKING:
    from ..agent.config import Config

_T = TypeVar("_T")
_INBOX_LIMIT = 128
_RENEW_SECONDS = 10
_DB_SECONDS = 12
_CALL_SECONDS = 25  # Database check plus NATS connect/publish and flush.
_log = logging.getLogger(__name__)


async def _db(fn: Callable[..., _T], *args: Any) -> _T:
    work = asyncio.get_running_loop().run_in_executor(None, fn, *args)
    return await asyncio.wait_for(work, _DB_SECONDS)


class SecureAgentBroker:
    """One Agent owns start/stop. Concurrent senders submit to its private loop.

    Use an unused SecureNats channel and a dedicated Registry. A successful
    send acknowledges only the broker flush. Stop and create a fresh instance
    after session failure. Never reuse a channel or mutate its setup policy.
    """

    CAPABILITIES = BrokerCapabilities(
        cross_process=True, supports_routability_check=True
    )

    def __init__(
        self, channel: SecureNats, registry: Registry, capability: str
    ) -> None:
        self._agent = channel._agent
        if self._agent != registry.db.user or self._agent != self._agent.lower():
            raise SecurityError(
                "Secure Agent requires a matching lowercase database login"
            )
        self._channel = channel
        self._registry = registry
        self._capability = capability
        self._local = AgentRegistry()
        self._config: Config | None = None
        self._thread: threading.Thread | None = None
        self._ready: Future[None] = Future()
        self._closed = threading.Event()
        self._loop: asyncio.AbstractEventLoop
        self._stop: asyncio.Event
        self._token: str
        self._refused = self._delivered = 0

    def _validate(self, config: Config) -> None:
        if (
            config.agent_id != self._agent
            or config.capabilities != [self._capability]
            or config.broker_url != self._channel._url.replace("tls://", "nats://")
            or config.security is not None
            or config.performance is not None
        ):
            raise SecurityError("Conflicting secure Agent configuration")

    def _bind(self, config: Config, pending: Callable[[], int]) -> None:
        self._validate(config)
        if self._config is not None:
            raise SecurityError("Secure broker already bound")
        self._config = config
        self._pending = pending

    def get_registry(self) -> AgentRegistry:
        """Keep Agent bookkeeping out of process-wide discovery."""
        return self._local

    def connect(self) -> None:
        """Validate configuration. The subscription owns the connection."""
        if self._config is None or self._closed.is_set():
            raise SecurityError("Expected a fresh Agent-bound broker")
        self._validate(self._config)

    def subscribe(self, agent_id: str, handler: Callable[[Message], None]) -> None:
        self.connect()
        if agent_id != self._agent or self._thread is not None:
            raise SecurityError("Expected one subscription for this identity")
        self._thread = threading.Thread(
            target=self._run, args=(handler,), daemon=True, name="maple-secure-agent"
        )
        self._thread.start()
        self._ready.result(timeout=_CALL_SECONDS)

    def _run(self, handler: Callable[[Message], None]) -> None:
        try:
            asyncio.run(self._session(handler))
        except Exception as exc:
            self._closed.set()
            if not self._ready.done():
                self._ready.set_exception(exc)
            else:
                _log.error("Secure Agent session closed (%s)", type(exc).__name__)

    async def _session(self, handler: Callable[[Message], None]) -> None:
        self._loop = asyncio.get_running_loop()
        self._stop = asyncio.Event()
        async with self._channel:
            self._token = await _db(
                self._registry.register, self._agent, [self._capability]
            )
            tasks: list[asyncio.Task[None]] = []
            try:
                if not await self._live(self._agent):
                    raise SecurityError("Secure Agent registration unavailable")
                tasks = [
                    asyncio.create_task(self._receive(link, handler))
                    for link in self._channel._incoming
                ]
                tasks.append(asyncio.create_task(self._renew()))
                self._ready.set_result(None)
                done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
                for finished in done:
                    finished.result()
            finally:
                self._closed.set()
                for task in tasks:
                    task.cancel()
                await asyncio.gather(*tasks, return_exceptions=True)
                try:
                    await _db(self._registry.withdraw, self._agent, self._token)
                except (DurableError, asyncio.TimeoutError):
                    _log.warning(
                        "Could not withdraw secure registration, awaiting expiry"
                    )

    async def _renew(self) -> None:
        while not self._closed.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), _RENEW_SECONDS)
            except asyncio.TimeoutError:
                self._channel._client()
                await _db(self._registry.renew, self._agent, self._token)

    async def _live(self, peer: str) -> bool:
        live = await _db(
            _route_live,
            self._registry,
            self._agent,
            self._token,
            peer,
            self._capability,
        )
        self._channel._client()
        return live and not self._closed.is_set()

    async def _receive(self, link: Link, handler: Callable[[Message], None]) -> None:
        while not self._closed.is_set():
            try:
                message = await self._channel.receive(link)
            except asyncio.TimeoutError:
                continue
            except SecurityError:
                self._channel._client()  # A failed session must not spin.
                self._refused += 1
                continue
            try:
                allowed = await self._live(link.sender)
            except (DurableError, asyncio.TimeoutError):
                allowed = False
            # One loop owns admission. No await between this check and the
            # handler. Leave room for filtered readers returning their items
            # without blocking the loop on a bounded Queue.put().
            if (
                allowed
                and message.message_type.isprintable()
                and self._pending() < _INBOX_LIMIT
            ):
                handler(message)
                self._delivered += 1
            else:
                self._refused += 1

    def _call(self, operation: Coroutine[Any, Any, _T]) -> _T:
        if self._closed.is_set() or not self._ready.done():
            operation.close()
            raise SecurityError("Secure Agent session unavailable")
        try:
            pending = asyncio.run_coroutine_threadsafe(operation, self._loop)
        except RuntimeError:
            operation.close()
            raise
        try:
            return pending.result(timeout=_CALL_SECONDS)
        except FutureTimeout:
            pending.cancel()
            raise

    def _allowed(self, peer: str) -> bool:
        return (
            any(edge.receiver == peer for edge in self._channel._outgoing)
            and self._channel._policy._check_sender(self._agent, peer).is_ok()
        )

    def is_routable(self, agent_id: str) -> bool:
        """Check the directed policy and live ownership. Never cache a grant."""
        try:
            return self._allowed(agent_id) and self._call(self._live(agent_id))
        except (
            CancelledError,
            DurableError,
            SecurityError,
            RuntimeError,
            FutureTimeout,
            asyncio.TimeoutError,
        ):
            return False

    def discover(self) -> tuple[str, ...]:
        """Return authorized live destinations for this broker's capability."""
        peers = {edge.receiver for edge in self._channel._outgoing}
        return tuple(sorted(peer for peer in peers if self.is_routable(peer)))

    async def _send(self, message: Message) -> str:
        peer = message.receiver
        if (
            not peer
            or not message.message_type.isprintable()
            or not self._allowed(peer)
            or not await self._live(peer)
        ):
            raise SecurityError("Secure route unavailable")
        await self._channel.send(message)
        return str(message.message_id)

    def send(self, message: Message) -> str:
        """Pin routing fields across the registry await. SecureNats checks the wire."""
        return self._call(self._send(copy(message)))

    def get_statistics(self) -> dict[str, int]:
        """Counts at inbound admission. Core provides no delivery receipts."""
        return {"delivered": self._delivered, "refused": self._refused}

    def unsubscribe(self, agent_id: str) -> None:
        if agent_id != self._agent:
            raise SecurityError("Wrong secure Agent identity")
        self.disconnect()

    def disconnect(self) -> None:
        """Close admission immediately, allowing bounded time for withdrawal."""
        if self._thread is None:
            return
        if not self._closed.is_set():
            self._closed.set()
            self._loop.call_soon_threadsafe(self._stop.set)
        self._thread.join(timeout=_DB_SECONDS + 1)
        if self._thread.is_alive():
            raise TimeoutError("Secure Agent shutdown timed out")

    def publish(self, topic: str, message: Message) -> str:
        raise SecurityError("Secure Agent supports directed messages only")

    def subscribe_topic(self, topic: str, handler: Callable[..., Any]) -> None:
        raise SecurityError("Secure Agent supports directed messages only")
