# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Read-only data and infrastructure operations for the Connect gateway."""

from contextlib import closing
from typing import Any, Callable, Dict, List, Mapping, Optional

from ..contract import ConnectError, Operation
from ..devops import _credential, _inventory, _reader, _targets
from ..devops.profile import Data, Parts, require
from . import cloud, databases, storage
from .objects import s3_reader

__all__ = ["data_reader", "data_inventory"]
_GROUPS = {
    "database": databases.PROFILES,
    "storage": storage.PROFILES,
    "cloud": cloud.PROFILES,
}
_PROFILES = {name: p for profiles in _GROUPS.values() for name, p in profiles.items()}
_STANDARD = (
    "SELECT table_schema, table_name, COUNT(*) FROM information_schema.columns "
    "WHERE table_schema = %s AND table_name = %s GROUP BY table_schema, table_name"
)
# Query text is selected only by a trusted dialect, never built from input.
_SQL = {
    "postgresql": ("PostgreSQL", _STANDARD),
    "mysql": ("MySQL", _STANDARD),
    "sqlserver": ("SQL Server", _STANDARD.replace("%s", "?")),
    "oracle": (
        "Oracle Database",
        "SELECT owner, table_name, COUNT(*) FROM all_tab_columns "
        "WHERE owner = :1 AND table_name = :2 GROUP BY owner, table_name",
    ),
    "snowflake": ("Snowflake", _STANDARD),
}


def data_inventory(query: str = "") -> List[Data]:
    """List supported data profiles without opening accounts or connections."""
    rows = _inventory(_GROUPS, query)
    for slug, title in [("s3", "Amazon S3")] + [(k, v[0]) for k, v in _SQL.items()]:
        category = "storage" if slug == "s3" else "database"
        if query.casefold() in f"{slug}.read {title} {category}".casefold():
            rows.append(
                {
                    "operation": slug + ".read",
                    "title": title,
                    "category": category,
                    "host": None,
                    "parameters": (
                        ["bucket", "region", "key"]
                        if slug == "s3"
                        else ["schema", "table"]
                    ),
                    "auth": "presigned-head" if slug == "s3" else "dbapi",
                    "approval": True,
                }
            )
    return sorted(rows, key=lambda row: row["operation"])


def data_reader(
    provider: str,
    resources: Mapping[str, Parts],
    *,
    host: Optional[str] = None,
    credential: Optional[str] = None,
    connect: Optional[Callable[[str], Any]] = None,
) -> Operation:
    """Bind aliases to metadata. SQL requires a dedicated DB-API connection factory."""
    if type(provider) is not str:
        raise ConnectError("invalid")
    if provider in _PROFILES and connect is None:
        return _reader(_PROFILES, provider, resources, host, credential)
    if host is not None:
        raise ConnectError("invalid")
    alias = _credential(provider, credential)
    if provider == "s3" and connect is None:
        return s3_reader(resources, alias)
    if provider not in _SQL or not callable(connect):
        raise ConnectError("invalid")
    targets = _targets(resources, 2)
    title, query = _SQL[provider]
    factory = connect

    def lookup(args: Dict[str, str], secret: Optional[str]) -> Data:
        target = targets.get(args["resource"])
        if target is None or not secret:
            raise ConnectError("denied")
        try:
            with closing(factory(secret)) as db, closing(db.cursor()) as cursor:
                cursor.execute(query, target)
                row = cursor.fetchone()
                require(
                    row is not None and len(row) == 3 and (row[0], row[1]) == target
                )
                count = row[2]
                require(
                    type(count) is int
                    and 0 < count < 2**31
                    and cursor.fetchone() is None
                )
                return {"column_count": count}
        except Exception:
            failure = ConnectError("failed")
        raise failure

    return Operation(
        provider + ".read",
        f"Count visible {title} columns.",
        ("resource",),
        lookup,
        credential=alias,
    )
