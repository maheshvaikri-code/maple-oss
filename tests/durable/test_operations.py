"""Separate host instances charge the same fenced writer."""

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from maple.connect.control_store import PostgresControlStore
from maple.operations.quota import QuotaError
from maple.operations.runtime import Boundary, Failure
from maple.operations.shared import SharedQuota


@pytest.mark.durable
def test_shared_operations(durable_db):
    name = uuid4().hex
    store = PostgresControlStore(durable_db.connect)
    store.initialize()
    limits = {"tenant": 4, "actor": 3}
    quota = SharedQuota(store, name, limits, 86400)
    with pytest.raises(QuotaError):
        quota.consume({"tenant": "a", "actor": "b"})
    quota.initialize()

    def invoke(i):
        other = SharedQuota(
            PostgresControlStore(durable_db.connect), name, limits, 86400
        )
        host = Boundary("blue", quota=other)
        try:
            return host.call("agent", str(i), lambda: 200, cost=2)
        except Failure as exc:
            return exc.status

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(invoke, range(8))) == [200] * 2 + [429] * 6
    quota.initialize()
    assert invoke(9) == 429
    with pytest.raises(QuotaError):
        SharedQuota(store, name, {"tenant": 5}).initialize()
