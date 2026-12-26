"""Migration integrity in the opt-in disposable PostgreSQL authority."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from maple.durable.db import Database, DurableError, _digest, _install, _migrations


def test_pinned_order() -> None:
    for checksum, statements in _migrations():
        assert _digest(statements) == checksum
        assert _digest(statements[::-1]) != checksum


@pytest.mark.durable
def test_repeat_install_serializes(durable_db: Database) -> None:
    with durable_db._transaction() as cur:
        cur.execute("SELECT * FROM maple_v1.schema_migrations ORDER BY revision")
        before = cur.fetchall()
    assert len(before) == len(_migrations())
    with ThreadPoolExecutor(max_workers=2) as pool:
        for future in [pool.submit(durable_db.install) for _ in range(2)]:
            future.result(timeout=15)
    with durable_db._transaction() as cur:
        cur.execute("SELECT * FROM maple_v1.schema_migrations ORDER BY revision")
        assert cur.fetchall() == before
        cur.execute(
            "SELECT has_table_privilege('maple_test_worker',"
            "'maple_v1.schema_migrations','UPDATE')"
        )
        assert cur.fetchone()[0] is False


@pytest.mark.durable
@pytest.mark.parametrize("fault", ["future", "changed", "bundle", "column"])
def test_schema_drift_rejected(durable_db: Database, fault: str) -> None:
    revisions = _migrations()
    expected = "SCHEMA_VERSION_MISMATCH"
    if fault == "bundle":
        expected = "MIGRATION_CHECKSUM_MISMATCH"
        revisions = ((revisions[0][0], ("SELECT 1",)),)
    if fault == "column":
        expected = "SCHEMA_INCOMPLETE"
    # The expected exception aborts the private transaction containing the fault.
    with pytest.raises(DurableError, match="^" + expected + "$"):
        with durable_db._transaction() as cur:
            if fault == "future":
                cur.execute(
                    "INSERT INTO maple_v1.schema_migrations "
                    "VALUES (999, repeat('a',64))"
                )
            elif fault == "changed":
                cur.execute(
                    "UPDATE maple_v1.schema_migrations "
                    "SET digest=repeat('a',64) WHERE revision=1"
                )
            elif fault == "column":
                cur.execute("ALTER TABLE maple_v1.tasks ADD COLUMN extra text")
            _install(cur, revisions)
            pytest.fail("schema drift was accepted")
    durable_db.install()


@pytest.mark.durable
def test_upgrade_rolls_back_ddl_and_history(durable_db: Database) -> None:
    name = "probe_" + uuid4().hex
    first = (f"CREATE TABLE maple_v1.{name}(id integer PRIMARY KEY)",)
    second = ("SELECT 1/0",)
    revisions = _migrations() + ((_digest(first), first), (_digest(second), second))
    with pytest.raises(DurableError, match="^DATABASE_ERROR$"):
        with durable_db._transaction() as cur:
            _install(cur, revisions)
    with durable_db._transaction() as cur:
        cur.execute("SELECT to_regclass(%s)", ("maple_v1." + name,))
        assert cur.fetchone()[0] is None
        cur.execute("SELECT count(*) FROM maple_v1.schema_migrations")
        assert cur.fetchone()[0] == len(_migrations())


@pytest.mark.durable
def test_missing_task_uniqueness_rejected(durable_db: Database) -> None:
    with pytest.raises(DurableError, match="^SCHEMA_INCOMPLETE$"):
        with durable_db._transaction() as cur:
            cur.execute("ALTER TABLE maple_v1.tasks RENAME TO original_tasks")
            cur.execute(
                "CREATE TABLE maple_v1.tasks (LIKE maple_v1.original_tasks, "
                "PRIMARY KEY(task_id), FOREIGN KEY(run_id) "
                "REFERENCES maple_v1.runs(run_id))"
            )
            _install(cur, _migrations())
            pytest.fail("missing task identity was accepted")
    durable_db.install()
