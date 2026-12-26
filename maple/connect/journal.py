# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Append-only, host-owned audit history and estimated usage (ADR 211)."""

from typing import Any, Callable, Dict, List, Mapping

from .contract import ConnectError
from .control_store import _Rejected, _Store
from .gateway import _ID, _NAME, _matches, _principal

__all__ = ["OperationsJournal"]

_Audit = Callable[[str, str, str, str, str], None]
_MAX_INT = 2**63 - 1
_METRICS = ("calls", "successes", "failed", "denied", "incomplete", "cost_micros")
_COLUMNS = ("id", "region", "operation", "actor", "event", "request_id", "timestamp")
_OUTCOMES = {
    "success": "successes",
    "failed": "failed",
    "invalid": "failed",
    "denied": "denied",
    None: "incomplete",
}


class OperationsJournal:
    """Thread-safe for trusted hosts using the same fenced writer as the workers.

    Supply opaque identifiers only. Hosts must authorize tenant reads and restrict
    direct database access. A lost acknowledgement requires reconciliation.
    """

    def __init__(self, store: _Store):
        self._store = store

    def initialize(self) -> None:
        """Create the v1 journal before starting workers. Safe to repeat."""
        text = 'TEXT COLLATE "C"' if self._store._postgres else "TEXT"
        with self._store._transaction() as cur:
            cur.execute(f"""CREATE TABLE IF NOT EXISTS maple_connect_journal (
                tenant {text} NOT NULL, id BIGINT NOT NULL CHECK (id > 0),
                region {text} NOT NULL, operation {text} NOT NULL,
                actor {text} NOT NULL, request_id {text} NOT NULL,
                event {text} NOT NULL, recorded DOUBLE PRECISION NOT NULL,
                phase INTEGER NOT NULL, price BIGINT,
                PRIMARY KEY (tenant, id),
                UNIQUE (tenant, request_id, phase),
                CHECK ((phase=0 AND event='start' AND price IS NOT NULL AND price>=0)
                    OR (phase=1 AND event IN ('success','denied','failed','invalid')
                        AND price IS NULL)))""")

    def sink(self, region: str, prices: Mapping[str, int]) -> _Audit:
        """Return a synchronous audit callback with a private price snapshot.

        Prices are estimated USD micros per success, zero for unlisted operations.
        The first start fixes the price even across restarts and exact replays.
        The console reserves the region IDs admin.pause and admin.resume.
        """
        if (
            not _matches(_ID, region)
            or region in ("admin.pause", "admin.resume")
            or not isinstance(prices, Mapping)
        ):
            raise ConnectError("invalid")
        rates = dict(prices)
        if any(
            not _matches(_NAME, key)
            or type(rate) is not int
            or not 0 <= rate <= _MAX_INT
            for key, rate in rates.items()
        ):
            raise ConnectError("invalid")

        return self._sink(region, rates)

    def _admin_sink(self, enabled: bool) -> _Audit:
        if type(enabled) is not bool:
            raise ConnectError("invalid")
        return self._sink("admin.resume" if enabled else "admin.pause", {})

    def _sink(self, region: str, rates: Mapping[str, int]) -> _Audit:
        def record(
            tenant: str, actor: str, name: str, event: str, request_id: str
        ) -> None:
            _principal(tenant, actor)
            if (
                not _matches(_NAME, name)
                or not _matches(_ID, request_id)
                or type(event) is not str
                or (event != "start" and event not in _OUTCOMES)
            ):
                raise ConnectError("invalid")
            phase = int(event != "start")
            price = None if phase else rates.get(name, 0)
            # The tenant writer lock orders both correlation and cursor IDs by
            # commit, so readers never skip an earlier uncommitted event.
            with self._store._transaction(tenant) as cur:
                cur.execute(
                    self._store._sql(
                        "SELECT region,operation,actor,event "
                        "FROM maple_connect_journal "
                        "WHERE tenant=? AND request_id=? ORDER BY phase"
                    ),
                    (tenant, request_id),
                )
                prior = cur.fetchall()
                identity = (region, name, actor)
                if prior and tuple(prior[0]) != (*identity, "start"):
                    raise _Rejected("conflict")
                if len(prior) > phase and tuple(prior[phase]) == (*identity, event):
                    return
                if len(prior) != phase:
                    raise _Rejected("conflict")
                cur.execute(
                    self._store._sql(
                        "INSERT INTO maple_connect_journal "
                        "(tenant,id,region,operation,actor,request_id,"
                        "event,recorded,phase,price) "
                        "SELECT ?,COALESCE(MAX(id),0)+1,?,?,?,?,?,?,?,? "
                        "FROM maple_connect_journal WHERE tenant=?"
                    ),
                    (
                        tenant,
                        *identity,
                        request_id,
                        event,
                        self._store._now(cur),
                        phase,
                        price,
                        tenant,
                    ),
                )
                if cur.rowcount != 1:
                    raise ValueError

        return record

    def events(
        self, tenant: str, *, after: int = 0, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Read 1–500 events after a tenant-local ID, timestamped in Unix seconds."""
        if (
            not _matches(_ID, tenant)
            or type(after) is not int
            or not 0 <= after <= _MAX_INT
            or type(limit) is not int
            or not 1 <= limit <= 500
        ):
            raise ConnectError("invalid")
        with self._store._transaction() as cur:
            cur.execute(
                self._store._sql(
                    "SELECT id,region,operation,actor,event,request_id,recorded "
                    "FROM maple_connect_journal WHERE tenant=? AND id>? "
                    "ORDER BY id LIMIT ?"
                ),
                (tenant, after, limit),
            )
            return [dict(zip(_COLUMNS, row)) for row in cur.fetchall()]

    def report(self, tenant: str) -> Dict[str, Any]:
        """Summarize starts and outcomes. Invalid requests count as failures."""
        if not _matches(_ID, tenant):
            raise ConnectError("invalid")
        with self._store._transaction() as cur:
            # Group by price and multiply in Python to avoid SQLite SUM overflow.
            cur.execute(
                self._store._sql("""
                SELECT s.region,s.operation,t.event,s.price,COUNT(*)
                FROM maple_connect_journal s LEFT JOIN maple_connect_journal t
                ON t.tenant=s.tenant AND t.request_id=s.request_id AND t.phase=1
                WHERE s.tenant=? AND s.phase=0
                GROUP BY s.region,s.operation,t.event,s.price
                ORDER BY s.region,s.operation
            """),
                (tenant,),
            )
            totals = dict.fromkeys(_METRICS, 0)
            rows: List[Dict[str, Any]] = []
            for region, name, event, price, count in cur:
                if not rows or (rows[-1]["region"], rows[-1]["operation"]) != (
                    region,
                    name,
                ):
                    rows.append(
                        dict(dict.fromkeys(_METRICS, 0), region=region, operation=name)
                    )
                for target in (totals, rows[-1]):
                    target["calls"] += count
                    target[_OUTCOMES[event]] += count
                    if event == "success":
                        target["cost_micros"] += price * count
            return dict(totals, rows=rows)
