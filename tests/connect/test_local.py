# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from typing import Dict

import pytest

from maple.connect.contract import ConnectError, Operation
from maple.connect.local import local_operations

FILES = {
    "catalog.lookup": "catalog.csv",
    "records.lookup": "records.json",
    "inventory.lookup": "inventory.sqlite",
}


@pytest.fixture
def ops(tmp_path: Path) -> Dict[str, Operation]:
    return {op.name: op for op in local_operations(tmp_path)}


@pytest.mark.parametrize("name", FILES)
def test_missing_symlink_and_oversize_fail_closed(
    ops: Dict[str, Operation], tmp_path: Path, name: str
) -> None:
    path = tmp_path / FILES[name]
    with pytest.raises(ConnectError):
        ops[name].handler({"id": "a"}, None)
    assert not path.exists()
    target = tmp_path / "private"
    target.write_text("id,name\na,A" if name == "catalog.lookup" else '[{"id":"a"}]')
    if name == "inventory.lookup":
        target = tmp_path / "private.db"
        seed_inventory(target)
    path.symlink_to(target)
    with pytest.raises(ConnectError):
        ops[name].handler({"id": "a"}, None)
    path.unlink()
    path.write_bytes(b" " * (1024 * 1024 + 1))
    with pytest.raises(ConnectError):
        ops[name].handler({"id": "a"}, None)


@pytest.mark.parametrize(
    "name,data",
    [
        ("catalog.lookup", "id,name\na"),
        ("catalog.lookup", "id,id,name\na,a,test"),
        ("records.lookup", "{}"),
        ("records.lookup", '[{"id":"a"},{"id":"a"}]'),
        ("records.lookup", '[{"id":"a","value":NaN}]'),
        ("records.lookup", '[{"id":"a","value":"' + "x" * 65536 + '"}]'),
        ("inventory.lookup", "bad db"),
    ],
    ids=["short", "header", "shape", "duplicate", "nan", "result", "database"],
)
def test_invalid_source(
    ops: Dict[str, Operation], tmp_path: Path, name: str, data: str
) -> None:
    (tmp_path / FILES[name]).write_text(data)
    with pytest.raises(ConnectError, match="local_error"):
        ops[name].handler({"id": "a"}, None)


def seed_inventory(path: Path) -> None:
    with closing(sqlite3.connect(path)) as db:
        db.execute(
            "CREATE TABLE items(id TEXT PRIMARY KEY, name TEXT, quantity INTEGER)"
        )
        db.execute("INSERT INTO items VALUES ('a', 'Bolt', 3)")
        db.commit()


def test_inventory_rejects_view(tmp_path: Path, ops: Dict[str, Operation]) -> None:
    with closing(sqlite3.connect(tmp_path / "inventory.sqlite")) as db:
        db.execute(
            "CREATE VIEW items AS SELECT 'a' AS id, 'Bolt' AS name, 3 AS quantity"
        )
    with pytest.raises(ConnectError):
        ops["inventory.lookup"].handler({"id": "a"}, None)


def test_lookup_is_exact_concurrent_and_read_only(
    tmp_path: Path, ops: Dict[str, Operation]
) -> None:
    (tmp_path / "catalog.csv").write_text('id,name\na,"Bolt, M6"', encoding="utf-8")
    (tmp_path / "records.json").write_text(
        '[{"id":"a","tags":["é"]}]', encoding="utf-8"
    )
    seed_inventory(tmp_path / "inventory.sqlite")
    expected = {
        "catalog.lookup": {"id": "a", "name": "Bolt, M6"},
        "records.lookup": {"id": "a", "tags": ["é"]},
        "inventory.lookup": {"id": "a", "name": "Bolt", "quantity": 3},
    }
    assert ops.keys() == expected.keys()
    before = {p: p.read_bytes() for p in tmp_path.iterdir()}
    with ThreadPoolExecutor(max_workers=4) as pool:
        for name, op in ops.items():
            assert op.fields == ("id",) and not op.approval
            futures = [
                pool.submit(op.handler, {"id": i}, None)
                for i in ("a", "' OR 1=1 --", "../private", "a")
            ]
            assert [f.result() for f in futures] == [
                expected[name],
                None,
                None,
                expected[name],
            ]
    assert {p: p.read_bytes() for p in tmp_path.iterdir()} == before


def test_duplicate_json_keys_fail_closed(
    tmp_path: Path, ops: Dict[str, Operation]
) -> None:
    (tmp_path / "records.json").write_text('[{"id":"b","id":"a"}]')
    with pytest.raises(ConnectError):
        ops["records.lookup"].handler({"id": "a"}, None)


def test_linked_directory_fails_closed(tmp_path: Path) -> None:
    (tmp_path / "catalog.csv").write_text("id,name\na,A")
    link = tmp_path / "alias"
    link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ConnectError):
        local_operations(link)[0].handler({"id": "a"}, None)


def test_inventory_rejects_pending_wal(
    tmp_path: Path, ops: Dict[str, Operation]
) -> None:
    seed_inventory(tmp_path / "inventory.sqlite")
    (tmp_path / "inventory.sqlite-wal").touch()
    with pytest.raises(ConnectError):
        ops["inventory.lookup"].handler({"id": "a"}, None)
