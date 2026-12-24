# Local pool plan

P1–P2. Add maple/durable/pool.py and tests/durable/test_pool.py.
Public entry maple.durable.pool.run_pool(db, workspace, prefix, workflow,
version, handlers, *, size, stop, idle_seconds=1.0, lease_seconds=15)
returns None. IDs use prefix-1 through prefix-size. stop is a threading.Event
owned by one invocation, set by the caller for drain or the pool on failure.
Idle delay 0.05–60 seconds. Keep package exports and existing CLI intact.

P3. tests/durable/test_pool_live.py exercises independent processes,
concurrency, discovery, clean withdrawal and replacement with live PostgreSQL.
P4. docs/agent-pools.md and docs/plans/pool-site.md cover usage and offline
three-host preparation. Rehearse locally, review independently and package.
