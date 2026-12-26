# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Regional admission and host-controlled single-writer failover."""

from threading import Lock
from typing import Any, Callable, Dict, Mapping, Optional, Sequence, Tuple
from uuid import uuid4

from .contract import ConnectError
from .control_store import _Doc, _Store
from .distributed import _VERSION, DistributedConnectorManager
from .gateway import _ID, _matches, _principal

__all__ = ["RegionalRouter", "FailoverCoordinator"]


class RegionalRouter:
    """Thread-safe with a thread-safe, deadline-bounded host probe.

    Each trusted worker must share this tenant and store instance. The final
    policy read admits a call. Draining does not cancel admitted calls.
    """

    def __init__(
        self,
        tenant: str,
        store: _Store,
        workers: Mapping[str, DistributedConnectorManager],
        probe: Callable[[str], bool],
    ):
        if (
            not _matches(_ID, tenant)
            or not isinstance(store, _Store)
            or not isinstance(workers, Mapping)
            or not callable(probe)
        ):
            raise ConnectError("invalid")
        self._workers = dict(workers)
        for region, worker in self._workers.items():
            if (
                not _matches(_ID, region)
                or region in ("admin.pause", "admin.resume")
                or not isinstance(worker, DistributedConnectorManager)
                or worker._tenant != tenant
                or worker._store is not store
            ):
                raise ConnectError("invalid")
        self._key = "@regions:" + tenant
        self._tenant = tenant
        self._store = store
        self._probe = probe

    def _valid(self, order: Sequence[str]) -> bool:
        return (
            len(order) <= len(self._workers)
            and all(_matches(_ID, r) and r in self._workers for r in order)
            and len(set(order)) == len(order)
        )

    def _policy(self, row: Optional[_Doc]) -> _Doc:
        if row is None:
            return dict(version=None, order=[])
        if (
            row.keys() != {"tenant", "version", "order"}
            or row["tenant"] != self._key
            or not _matches(_VERSION, row["version"])
            or type(row["order"]) is not list
            or not self._valid(row["order"])
        ):
            raise ConnectError("control_unavailable")
        return dict(version=row["version"], order=row["order"])

    def configure(self, order: Sequence[str], *, expected: Optional[str] = None) -> str:
        """Replace the ordered allowlist. Omit expected only on first creation."""
        if type(order) not in (list, tuple) or (
            expected is not None and not _matches(_VERSION, expected)
        ):
            raise ConnectError("invalid")
        regions = list(order)
        if not self._valid(regions):
            raise ConnectError("invalid")

        def update(row: Optional[_Doc], now: float) -> Tuple[_Doc, str]:
            if self._policy(row)["version"] != expected:
                raise ConnectError("conflict")
            version = uuid4().hex
            return dict(tenant=self._key, version=version, order=regions), version

        return self._store.transact(self._key, "order", update)

    def report(self) -> _Doc:
        """Return the current edit token and enabled regions in priority order."""
        return self._policy(self._store.read(self._key, "order"))

    def call(self, actor: str, name: str, arguments: Dict[str, str]) -> Any:
        """Skip failed health probes. Never retry after dispatch to a manager."""
        _principal(self._tenant, actor)
        policy = self.report()
        for region in policy["order"]:
            try:
                healthy = self._probe(region)
            except Exception:
                continue
            if type(healthy) is not bool:
                raise ConnectError("unavailable")
            if healthy:
                if self.report() != policy:
                    raise ConnectError("conflict")
                return self._workers[region].call(actor, name, arguments)
        raise ConnectError("unavailable")


class FailoverCoordinator:
    """Thread-safe single-incident guard. The host must ensure exclusive
    ownership across processes and restarts and keep the former writer fenced.

    Supply bounded synchronous callbacks pinned to one candidate. identify
    returns its opaque ID. fenced verifies independent fencing, replayed
    verifies required WAL coverage and documents checks expected control
    records. is_primary must change from False to True on promotion. promote
    must acknowledge success with True. All other checks require literal True.
    """

    def __init__(
        self,
        target: str,
        *,
        fenced: Callable[[], bool],
        identify: Callable[[], str],
        replayed: Callable[[], bool],
        documents: Callable[[], bool],
        promote: Callable[[], bool],
        is_primary: Callable[[], bool],
    ):
        if not _matches(_ID, target) or not all(
            map(callable, (fenced, identify, replayed, documents, promote, is_primary))
        ):
            raise ConnectError("invalid")
        self._target = target
        self._fenced = fenced
        self._identify = identify
        self._replayed = replayed
        self._documents = documents
        self._promote = promote
        self._is_primary = is_primary
        self._lock = Lock()
        self._state = "ready"

    @property
    def state(self) -> str:
        """One of ready, checking, unknown, reconciling or promoted."""
        with self._lock:
            return self._state

    def _claim(self, expected: str, active: str) -> None:
        with self._lock:
            if self._state != expected:
                raise ConnectError("conflict")
            self._state = active

    def _verified(self, primary: bool) -> bool:
        try:
            identity = self._identify()
            return (
                type(identity) is str
                and identity == self._target
                and self._fenced() is True
                and self._is_primary() is primary
                and self._replayed() is True
                and self._documents() is True
            )
        except Exception:
            return False

    def run(self, *, authorized: bool) -> None:
        """Attempt promotion once with explicit approval and verified evidence."""
        if authorized is not True:
            raise ConnectError("denied")
        self._claim("ready", "checking")
        final = "ready"
        try:
            if not self._verified(False):
                raise ConnectError("denied")
            # Even cancellation inside the host callback can follow a commit.
            final = "unknown"
            try:
                accepted = self._promote() is True
            except Exception:
                accepted = False
            if not accepted or not self._verified(True):
                raise ConnectError("outcome_unknown")
            final = "promoted"
        finally:
            with self._lock:
                self._state = final

    def reconcile(self) -> None:
        """Confirm a previously uncertain promotion without issuing another."""
        self._claim("unknown", "reconciling")
        final = "unknown"
        try:
            if not self._verified(True):
                raise ConnectError("outcome_unknown")
            final = "promoted"
        finally:
            with self._lock:
                self._state = final
