# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Compare application-owned SQLite tables and indexes against their creation SQL."""

import re
import sqlite3
from contextlib import closing
from functools import lru_cache
from typing import Dict, Tuple


def _catalog(db: sqlite3.Connection) -> Dict[str, Tuple[str, ...]]:
    # Compare tokens, preserving quoted strings and column/constraint order.
    return {
        name: tuple(re.findall(r"'(?:''|[^'])*'|\w+|[^\s]", sql))
        for name, sql in db.execute(
            "SELECT name,sql FROM sqlite_master WHERE type IN ('table','view','index')"
            " AND name NOT GLOB 'sqlite_*' AND sql IS NOT NULL"
        )
    }


@lru_cache(maxsize=32)
def _reference(statements: Tuple[str, ...]) -> Dict[str, Tuple[str, ...]]:
    with closing(sqlite3.connect(":memory:")) as reference:
        for sql in statements:
            reference.execute(sql)
        return _catalog(reference)


def schema(
    db: sqlite3.Connection,
    *statements: str,
    create: bool = False,
    version: int = 0,
    application: int = 0,
    companion: str = "",
) -> bool:
    """Create only on first use. Return True only for a newly created schema."""
    if not db.in_transaction:
        raise RuntimeError("schema check requires a transaction")
    if (
        db.execute("PRAGMA user_version").fetchone()[0] != version
        or db.execute("PRAGMA application_id").fetchone()[0] != application
    ):
        raise ValueError("unsupported database version or application")
    actual = _catalog(db)
    if companion:
        for name, tokens in _reference((companion,)).items():
            if actual.pop(name, tokens) != tokens:
                raise ValueError("incompatible companion schema")
    if not actual and create:
        for sql in statements:
            db.execute(sql)
        return True
    if actual != _reference(statements):
        raise ValueError("incompatible database schema")
    return False
