# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private local spend journal for a trusted host and stable POSIX paths."""

from __future__ import annotations

import json
import os
import sqlite3
import stat
from contextlib import closing, contextmanager
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
from typing import Dict, Iterator, NamedTuple, Optional, Tuple

from maple._sqlite_schema import schema

from .contract import Event, RateCard, _identifier, _integer
from .ledger import _open_lock, _private_path

_MAX_ROWS = 100000
_DDL = (
    """CREATE TABLE metadata (
        singleton INTEGER PRIMARY KEY CHECK(singleton=1),
        tenant TEXT NOT NULL, period TEXT NOT NULL,
        ceiling INTEGER NOT NULL CHECK(ceiling>=0),
        held INTEGER NOT NULL CHECK(held BETWEEN 0 AND ceiling),
        spent TEXT NOT NULL CHECK(length(spent) BETWEEN 1 AND 44),
        pending INTEGER NOT NULL CHECK(pending>=0),
        settled INTEGER NOT NULL CHECK(settled>=0 AND pending+settled<=100000),
        overages INTEGER NOT NULL CHECK(overages BETWEEN 0 AND settled),
        checksum TEXT NOT NULL)""",
    """CREATE TABLE reservations (
        producer TEXT NOT NULL, event_id TEXT NOT NULL,
        maximum INTEGER NOT NULL CHECK(maximum>0),
        binding TEXT NOT NULL, request TEXT NOT NULL, result TEXT,
        checksum TEXT NOT NULL, identity_hash TEXT NOT NULL UNIQUE,
        PRIMARY KEY(producer,event_id))""",
)


class _Totals(NamedTuple):
    held: int = 0
    spent: int = 0
    pending: int = 0
    settled: int = 0
    overages: int = 0

    def available(self, limit: int) -> int:
        return 0 if self.overages else limit - self.spent - self.held


def _binding(event: Event, rates: RateCard, maximum: int) -> str:
    return json.dumps(
        (
            maximum,
            event.tenant,
            event.producer,
            event.event_id,
            event.trace_id,
            event.model,
            event.agent,
            event.workflow,
            rates.rate_id,
            rates.input_rate,
            rates.output_rate,
            rates.cached_rate,
            rates.reasoning_rate,
        )
    )


class Budget:
    """Thread-safe, single-tenant period with up to 100,000 dispatches.

    Use a dedicated local file and owner-only directory as for Observe Ledger.
    The trusted host authenticates evidence and bounds each provider call.
    A lost acknowledgment consumes its hold indefinitely. Invalid requests,
    insufficient funds and unavailable storage raise ValueError.
    """

    def __init__(
        self, path: Path, tenant: str, *, period: str, limit_nusd: int
    ) -> None:
        _identifier(tenant)
        _identifier(period)
        _integer(limit_nusd)
        self._scope = (tenant, period, limit_nusd)
        try:
            self._path = _private_path(path)
            with _open_lock(self._path.parent):
                try:
                    os.close(
                        os.open(self._path, os.O_CREAT | os.O_EXCL | os.O_RDWR, 0o600)
                    )
                    created = True
                except FileExistsError:
                    created = False
                with self._transaction(initialize=created):
                    pass
        except OSError as exc:
            raise ValueError("cannot open private budget") from exc

    def _metadata(self, totals: _Totals) -> Tuple[object, ...]:
        # Two 63-bit factors per charge can exceed SQLite INTEGER. Bind only
        # canonical decimal text and do all arithmetic with Python integers.
        values = (
            *self._scope,
            totals.held,
            str(totals.spent),
            totals.pending,
            totals.settled,
            totals.overages,
        )
        # Detect accidental counter corruption without scanning all history.
        return (*values, sha256(json.dumps(values).encode()).hexdigest())

    def _save(self, db: sqlite3.Connection, totals: _Totals) -> None:
        db.execute(
            "INSERT OR REPLACE INTO metadata VALUES (1,?,?,?,?,?,?,?,?,?)",
            self._metadata(totals),
        )

    @contextmanager
    def _transaction(
        self, *, write: bool = False, initialize: bool = False
    ) -> Iterator[Tuple[sqlite3.Connection, _Totals]]:
        try:
            info = _private_path(self._path).lstat()
            if (
                not stat.S_ISREG(info.st_mode)
                or info.st_uid != os.geteuid()
                or info.st_nlink != 1
                or (info.st_size == 0) != initialize
                or stat.S_IMODE(info.st_mode) != 0o600
            ):
                raise ValueError("use an owner-only regular budget file (0600)")
            uri = self._path.as_uri() + "?mode=rw"
            with closing(sqlite3.connect(uri, uri=True, timeout=5)) as db, db:
                db.execute("PRAGMA synchronous=FULL")
                db.execute("BEGIN IMMEDIATE" if write or initialize else "BEGIN")
                if initialize:
                    db.execute("PRAGMA user_version=1")
                if schema(db, *_DDL, create=initialize, version=1):
                    self._save(db, _Totals())
                if db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='trigger'"
                ).fetchone():
                    raise ValueError("unexpected budget trigger")
                row = db.execute(
                    "SELECT tenant,period,ceiling,held,spent,pending,"
                    "settled,overages,checksum FROM metadata WHERE singleton=1"
                ).fetchone()
                if (
                    not row
                    or type(row[4]) is not str
                    or len(row[4]) > 44
                    or not row[4].isascii()
                    or not row[4].isdigit()
                    or any(type(value) is not int for value in (row[3], *row[5:8]))
                ):
                    raise ValueError("invalid budget metadata")
                totals = _Totals(row[3], int(row[4]), *row[5:8])
                if row != self._metadata(totals):
                    raise ValueError("budget metadata mismatch")
                count = db.execute("SELECT count(*) FROM reservations").fetchone()[0]
                if count != totals.pending + totals.settled:
                    raise ValueError("budget history incomplete")
                yield db, totals
        except (OSError, sqlite3.Error) as exc:
            raise ValueError("budget storage unavailable") from exc

    def _checksum(self, key: Tuple[str, str], record: Tuple[object, ...]) -> str:
        data = json.dumps((self._scope, key, record))
        return sha256(data.encode()).hexdigest()

    def _lookup(
        self, db: sqlite3.Connection, key: Tuple[str, str]
    ) -> Optional[Tuple[int, str, str, Optional[str]]]:
        # An altered primary key must not make a retry appear to be new.
        identity = self._checksum(key, ())
        rows = db.execute(
            "SELECT maximum,binding,request,result,checksum,"
            "producer,event_id,identity_hash FROM reservations "
            "WHERE (producer=? AND event_id=?) OR identity_hash=?",
            (*key, identity),
        ).fetchall()
        if not rows:
            return None
        row = rows[0]
        maximum, binding, request, result, checksum = row[:5]
        if (
            len(rows) != 1
            or row[5:] != (*key, identity)
            or type(maximum) is not int
            or type(binding) is not str
            or type(request) is not str
            or (result is not None and type(result) is not str)
            or checksum != self._checksum(key, row[:4])
        ):
            raise ValueError("budget reservation mismatch")
        return maximum, binding, request, result

    def _model(self, event: Event) -> Event:
        if type(event) is not Event:
            raise ValueError("expected Observe event")
        event = replace(event)
        if event.tenant != self._scope[0] or event.kind != "model":
            raise ValueError("expected tenant model event")
        return event

    def reserve(self, event: Event, *, rates: RateCard, maximum_nusd: int) -> bool:
        """Only True grants one dispatch. Exact replay returns False forever."""
        event = self._model(event)
        _integer(maximum_nusd)
        if (
            not maximum_nusd
            or event.status != "ok"
            or event.prompt_tokens is not None
            or event.rate_id
            or type(rates) is not RateCard
        ):
            raise ValueError("expected fresh model event, rates and positive maximum")
        key = (event.producer, event.event_id)
        claim = (
            maximum_nusd,
            _binding(event, replace(rates), maximum_nusd),
            json.dumps(event.to_dict(), sort_keys=True),
        )
        with self._transaction(write=True) as (db, totals):
            previous = self._lookup(db, key)
            if previous is not None and previous[:3] == claim:
                return False
            if previous is not None:
                raise ValueError("conflicting reservation")
            if (
                totals.pending + totals.settled >= _MAX_ROWS
                or maximum_nusd > totals.available(self._scope[2])
            ):
                raise ValueError("budget exhausted")
            record = (*claim, None)
            db.execute(
                "INSERT INTO reservations VALUES(?,?,?,?,?,?,?,?)",
                (*key, *record, self._checksum(key, record), self._checksum(key, ())),
            )
            self._save(
                db,
                totals._replace(
                    held=totals.held + maximum_nusd, pending=totals.pending + 1
                ),
            )
            return True

    def settle(self, event: Event) -> bool:
        """Record priced usage once, even after breach. Unknown usage stays held."""
        event = self._model(event)
        cost = event.cost_nusd
        if cost is None:
            raise ValueError("expected priced usage")
        rates = RateCard(
            event.rate_id,
            event.input_rate,
            event.output_rate,
            event.cached_rate,
            event.reasoning_rate,
        )
        key = (event.producer, event.event_id)
        result = json.dumps(event.to_dict(), sort_keys=True)
        with self._transaction(write=True) as (db, totals):
            row = self._lookup(db, key)
            if not row or row[1] != _binding(event, rates, row[0]):
                raise ValueError("no matching reservation")
            maximum, _, _, previous = row
            if previous == result:
                return False
            if previous is not None:
                raise ValueError("conflicting settlement")
            db.execute(
                "UPDATE reservations SET result=?,checksum=? "
                "WHERE producer=? AND event_id=?",
                (result, self._checksum(key, (*row[:3], result)), *key),
            )
            self._save(
                db,
                _Totals(
                    totals.held - maximum,
                    totals.spent + cost,
                    totals.pending - 1,
                    totals.settled + 1,
                    totals.overages + int(cost > maximum),
                ),
            )
            return True

    def snapshot(self) -> Dict[str, int]:
        """Aggregate reporting only. Available funds are zero after any breach."""
        with self._transaction() as (_, totals):
            limit = self._scope[2]
            return dict(
                limit_nusd=limit,
                held_nusd=totals.held,
                spent_nusd=totals.spent,
                available_nusd=totals.available(limit),
                pending=totals.pending,
                settled=totals.settled,
                overages=totals.overages,
            )
