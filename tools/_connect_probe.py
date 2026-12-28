"""Exercise one fixed Connect lookup in a fresh, private working directory."""

from __future__ import annotations

import os
import sqlite3
import stat
import sys
from contextlib import closing
from pathlib import Path
from typing import BinaryIO

_FILES = {
    "catalog.lookup": "catalog.csv",
    "records.lookup": "records.json",
    "inventory.lookup": "inventory.sqlite",
}


def _seed(path: Path, fixture: BinaryIO) -> dict[str, object]:
    if path.name == "catalog.csv":
        fixture.write(b"id,name,quantity\nb,Pin,2\na,Bolt,1\n")
        return dict(id="a", name="Bolt", quantity="1")
    if path.name == "records.json":
        fixture.write(b'[{"id":"b","stock":false},{"id":"a","stock":true}]')
        return dict(id="a", stock=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            "CREATE TABLE items(id TEXT PRIMARY KEY, name TEXT, quantity INTEGER)"
        )
        db.execute("INSERT INTO items VALUES ('b','Pin',2), ('a','Bolt',1)")
    return dict(id="a", name="Bolt", quantity=1)


def _snapshot(path: Path) -> tuple[int, int, bytes]:
    info = path.lstat()
    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_nlink != 1
        or info.st_size > 1024 * 1024
        or list(path.parent.iterdir()) != [path]
    ):
        raise ValueError("unexpected fixture")
    return info.st_ino, info.st_ctime_ns, path.read_bytes()


def _probe(name: str) -> None:
    from maple.connect.contract import ConnectError
    from maple.connect.local import local_operations
    from tools._enterprise_delivery import certify

    root = Path.cwd()
    info = root.stat()
    if (
        os.name != "posix"
        or info.st_uid != os.geteuid()
        or stat.S_IMODE(info.st_mode) != 0o700
        or any(root.iterdir())
    ):
        raise ValueError("expected private working directory")

    operations = local_operations(root)
    certify(operations)
    lookup = next(op.handler for op in operations if op.name == name)
    path = root / _FILES[name]
    with path.open("xb") as fixture:
        expected = _seed(path, fixture)
        fixture.flush()
        before = _snapshot(path)
        result = lookup({"id": "a"}, None)
        if (
            type(result) is not dict
            or result != expected
            or any(type(result[k]) is not type(v) for k, v in expected.items())
            or _snapshot(path) != before
        ):
            raise ValueError("invalid hit")
        if lookup({"id": "A"}, None) is not None or _snapshot(path) != before:
            raise ValueError("invalid miss")

        fixture.seek(0)
        fixture.write(b"malformed")
        fixture.truncate()
    before = _snapshot(path)
    try:
        lookup({"id": "a"}, None)
    except ConnectError as exc:
        if exc.code == "local_error" and _snapshot(path) == before:
            return
        raise
    raise ValueError("malformed snapshot accepted")


def _main() -> int:
    if (
        os.name != "posix"
        or not sys.flags.isolated
        or not sys.dont_write_bytecode
        or len(sys.argv) != 2
        or sys.argv[1] not in _FILES
    ):
        return 1
    try:
        os.umask(0o077)
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
        _probe(sys.argv[1])
    except Exception:
        # No exception text or fixture data crosses this process boundary.
        return 1
    print(sys.argv[1], "OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
