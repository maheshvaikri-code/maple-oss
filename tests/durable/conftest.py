"""Run only on an explicitly selected, isolated PostgreSQL test database."""

import os

import pytest

from maple.durable.db import Database


@pytest.fixture(scope="session")
def durable_db():
    if os.environ.get("MAPLE_TEST_POSTGRES") != "1":
        pytest.skip("set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database")
    db = Database.from_env()
    db.install()
    # Disposable login identities in the isolated test cluster. No passwords.
    with db._transaction() as cur:
        for role in ("maple_test_worker", "maple_test_approver", "maple_test_client"):
            cur.execute("SELECT 1 FROM pg_roles WHERE rolname=%s", (role,))
            if cur.fetchone() is None:
                cur.execute(f'CREATE ROLE "{role}" LOGIN')
    db.grant(db.user, "lab", "worker", "echo@1")
    db.grant(db.user, "lab", "submitter")
    db.grant(db.user, "lab", "operator")
    return db
