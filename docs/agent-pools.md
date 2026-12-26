# Persistent MAPLE agent pools

Use a pool when trusted handlers need to serve new durable tasks without
starting a process per request. One Python process hosts 1–32 slots. Each
slot owns its registration, claim and renewal. Multiple processes can
share one PostgreSQL authority and work queue. The database retains tasks
and results across process replacement. Application memory is ephemeral.

Pass the optional keyword `connection_limit` to run_pool to reuse 1–32 worker sessions per invocation. The default opens fresh connections. Read [session sizing and recovery](capacity.md#bound-worker-connections) before enabling reuse.

## Rehearse with the private kit

Use an empty directory, an isolated Python 3.12 environment and PostgreSQL
17 tools on PATH. Verify the ZIP against the release record before extraction.
The private Mac kit includes the pinned dependency wheels for CPython
3.12 on macOS arm64. Other platforms require a separate verified
wheelhouse. Never reuse the Mac binary wheels on Linux.

```sh
set -eu
umask 077
shasum -a 256 -c SHA256SUMS
WHEELHOUSE="$PWD/wheelhouse"
python -m pip install --no-index --find-links "$WHEELHOUSE" ./*.whl pg8000 pytest pytest-asyncio
mkdir verification
tar -xzf source.tar.gz -C verification tests tools examples benchmarks pyproject.toml
cd verification
python -m pytest -q -o addopts= tests/durable/test_pool.py
```

For the live test use a **new disposable local** PostgreSQL cluster
listening only on a private Unix socket with local test role access.
The test fixture installs schema and creates test logins. Never give it
a production connection. With MAPLE_PG_SOCKET, MAPLE_PG_DATABASE and
MAPLE_PG_USER set for the disposable owner, run

```sh
MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= -rs tests/durable/test_pool_live.py
```

Require one pass and no skip. Two processes hold four leases while a
fifth task waits. After drain a replacement completes the same queued run.

## Embed a pool

Have a separate owner install the [durable runtime](durable-runtime.md),
define an echo workflow with one pure action named echo and give the
worker login a worker grant for echo@1 in lab. Set the connection through
Database.from_env. For TCP use verified TLS and a protected secret source.
Keep the submitter and owner credentials out of the worker process.

```python
from threading import Event

from maple.durable import Database
from maple.durable.pool import run_pool


def serve(stop: Event) -> None:
    run_pool(
        Database.from_env(), "lab", "east", "echo", "1",
        {"echo": lambda payload, prior, effect_key: payload},
        size=2, stop=stop, idle_seconds=1.0, lease_seconds=15,
    )
```

Call serve with a fresh threading.Event from a supervised process. It
blocks until drain or failure. The supervisor requests drain with stop.set()
from another thread and waits for serve to return. Never clear or reuse
the event. A second process must choose another prefix, for example west.
Use registry discovery and the task ledger to verify execution.

- Prefixes accept 1–125 ASCII letters, digits, underscores, dots, colons
  or hyphens. The example registers east-1 and east-2. Active conflicts
  fail with AGENT_BUSY. Discovery during startup can show a partial set.
  Claims wait until every registration and executor submission succeeds.
- Idle waits are 0.05–60 seconds and interruptible. Busy slots poll again
  after each reported attempt. Budget for up to size / idle_seconds idle
  polls per second plus renewal traffic. Leases are 1–300 whole seconds.
- Stop prevents new iterations once observed. A poll already admitted
  can still acquire and complete a task. Drain keeps registrations alive
  through handler completion and attempts withdrawal even on failure.
  A failed withdrawal can leave a registration until expiry.
- Handler errors follow the workflow's immutable policy. Infrastructure
  errors stop sibling polling and propagate after drain. On uncertain
  commit or lost ownership reconcile receipts before restarting. Keep
  provider effects idempotent using the supplied effect key.
- Threads share memory, credentials and handler instances. Use thread-safe
  handlers with deadlines. A stuck handler can block shutdown indefinitely.
  Separate tenants and sensitive workloads by process, identity and OS
  isolation. Set external resource and shutdown limits. The pool does
  not provision VMs, restart itself, or implement a security sandbox.

See the [offline site plan](plans/pool-site.md) before multi-host work.
To roll back, stop dispatch, drain, verify withdrawal and reconcile pending
work before resuming existing single workers. No schema migration is needed.
