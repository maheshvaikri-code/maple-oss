"""Run Connect telemetry assertions on every host without relaxing Observe ACLs."""

import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Iterator, Tuple, Type

import pytest

from maple.observe.ledger import Ledger, _initialize


class _FixtureLedger(Ledger):
    """Test storage only. Use the real schema, event validation, writes and reads."""

    def __init__(self, path: Path, tenant: str, *, capacity: int = 100000) -> None:
        self._path = path
        self._tenant = tenant
        self._capacity = capacity
        with self._transaction(initialize=True):
            pass

    @contextmanager
    def _transaction(
        self, *, write: bool = False, initialize: bool = False
    ) -> Iterator[Tuple[sqlite3.Connection, int, int]]:
        with closing(sqlite3.connect(self._path)) as db, db:
            db.execute("BEGIN IMMEDIATE" if write or initialize else "BEGIN")
            if initialize:
                _initialize(db, self.tenant, self._capacity)
            tenant, floor, capacity = db.execute(
                "SELECT tenant, floor_ms, capacity FROM metadata WHERE singleton=1"
            ).fetchone()
            assert tenant == self.tenant
            yield db, floor, capacity


@pytest.fixture(
    params=[_FixtureLedger, Ledger] if os.name == "posix" else [_FixtureLedger]
)
def ledger_type(request: pytest.FixtureRequest) -> Type[Ledger]:
    """Also run each test on native private files wherever Ledger supports them."""
    cls: Type[Ledger] = request.param
    return cls
