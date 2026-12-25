# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
"""Exact ID lookups in trusted, static snapshots of at most 1 MiB each.

Example layouts (UTF-8 for both text files):

* catalog.csv contains a header "id,name" followed by "a,Bolt".
  Extra columns are returned as strings.
* records.json contains [{"id":"a","tags":["hardware"]}].
* inventory.sqlite contains CREATE TABLE items(id TEXT PRIMARY KEY,
  name TEXT, quantity INTEGER) with a row ('a', 'Bolt', 3).
  Supply a standalone snapshot with no pending journals or WAL.

Keep the directory private and unchanged during calls. Each lookup returns
one object (up to 64 KiB), None for no match, or raises ConnectError with
code local_error for unavailable, ambiguous or invalid source data.
"""

import csv
import json
import sqlite3
import stat
from contextlib import closing
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Tuple, Union

from .contract import ConnectError, Operation

_MAX_FILE_BYTES = 1024 * 1024
_MAX_RESULT_BYTES = 64 * 1024
_Row = Dict[str, object]


def _match(rows: Iterable[_Row], key: str) -> Optional[_Row]:
    found = None
    for row in rows:
        if (
            not isinstance(row, dict)
            or not isinstance(row.get("id"), str)
            or not row["id"]
        ):
            raise ConnectError("local_error")
        if row["id"] == key:
            if found is not None:
                raise ConnectError("local_error")
            found = row
    return found


def _catalog(path: Path, key: str) -> Optional[_Row]:
    with path.open(encoding="utf-8", newline="") as source:
        reader = csv.reader(source, strict=True)
        header = next(reader, [])
        if (
            not {"id", "name"}.issubset(header)
            or len(set(header)) != len(header)
            or "" in header
        ):
            raise ConnectError("local_error")

        def rows() -> Iterable[_Row]:
            for values in reader:
                if len(values) != len(header):
                    raise ConnectError("local_error")
                yield dict(zip(header, values))

        return _match(rows(), key)


def _records(path: Path, key: str) -> Optional[_Row]:
    def unique_fields(fields: List[Tuple[str, object]]) -> _Row:
        row = dict(fields)
        if len(row) != len(fields):
            raise ConnectError("local_error")
        return row

    rows = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(rows, list):
        raise ConnectError("local_error")
    return _match(rows, key)


def _inventory(path: Path, key: str) -> Optional[_Row]:
    # A standalone immutable snapshot needs no writable SQLite sidecars.
    if any(Path(f"{path}{suffix}").exists() for suffix in ("-wal", "-journal")):
        raise ConnectError("local_error")
    uri = path.as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True, timeout=1)) as db:
        table = db.execute(
            "SELECT 1 FROM sqlite_master "
            "WHERE name='items' AND type='table' AND rootpage>0"
        ).fetchone()
        if not table:
            raise ConnectError("local_error")
        db.row_factory = sqlite3.Row
        rows = db.execute(
            "SELECT id,name,quantity FROM items WHERE id = ? COLLATE BINARY LIMIT 2",
            (key,),
        )
        result = _match((dict(row) for row in rows), key)
        if result and (
            not isinstance(result["name"], str)
            or not isinstance(result["quantity"], int)
        ):
            raise ConnectError("local_error")
        return result


def local_operations(directory: Union[str, Path]) -> List[Operation]:
    """Register read-only directory lookups. Call via Gateway with {"id":"a"}."""
    root = Path(directory).absolute()

    def operation(
        name: str, filename: str, read: Callable[[Path, str], Optional[_Row]]
    ) -> Operation:
        path = root / filename

        def lookup(
            arguments: Dict[str, str], credential: Optional[str]
        ) -> Optional[_Row]:
            try:
                if root.is_symlink():
                    raise ConnectError("local_error")
                info = path.lstat()
                if not stat.S_ISREG(info.st_mode) or info.st_size > _MAX_FILE_BYTES:
                    raise ConnectError("local_error")
                result = read(path, arguments["id"])
                if len(json.dumps(result, allow_nan=False)) > _MAX_RESULT_BYTES:
                    raise ConnectError("local_error")
                return result
            except (
                OSError,
                ValueError,
                csv.Error,
                sqlite3.Error,
                RecursionError,
            ) as exc:
                raise ConnectError("local_error") from exc

        return Operation(
            f"{name}.lookup",
            f"Find an entry in {name} by exact ID.",
            ("id",),
            lookup,
            approval=False,
        )

    return [
        operation("catalog", "catalog.csv", _catalog),
        operation("records", "records.json", _records),
        operation("inventory", "inventory.sqlite", _inventory),
    ]
