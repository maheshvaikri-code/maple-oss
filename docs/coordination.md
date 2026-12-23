# Shared memory and work handoff

Use this optional module when two PostgreSQL logins need a shared workspace
or a transferable checkpoint. It requires the durable extra and Python 3.11+.
It leaves workflow runs, task leases, retries and registry incarnations alone.

## Provision a workspace

Use a dedicated schema owner and distinct, unprivileged participant logins.
Review existing grants first. The worker capability `coordination` gives
read access to **every** checkpoint and memory value in that workspace,
plus permission to write memory and create work. Reserve this capability
for trusted participants. The capability also permits existing worker
registration and discovery for `coordination`. Reserve this name before
installation and review all prior grants for it. Keep table access and schema creation owner-only.

Run this once as the deployment owner with the durable database environment
configured and both example logins already provisioned.

```python
from maple.durable import Database
from maple.durable.coordination import install_coordination

owner = Database.from_env()
owner.install()
install_coordination(owner)
for login in ("writer", "reviewer"):
    owner.grant(login, "team", "worker", "coordination")
```

The installer is explicit, transactional and repeatable. Grant after installing
so each login can execute the new function. The function checks the authenticated
`session_user` against workspace grants and holds matching grant rows through
commit. A successor must be a different login with the same workspace permission,
schema usage and function execution rights. Avoid shared logins, role reuse and
pools that collapse different callers onto one login.

## Transfer a checkpoint

Run each block with that participant's own durable connection environment.
Use fresh keys for each example run. As `writer`, create a shared reference
and a checkpoint, then transfer ownership.

```python
from maple.durable import Database
from maple.durable.coordination import Coordination

a = Coordination(Database.from_env(), "team")
a.write("reference", {"edition": 1}, expected=0)
draft = a.checkpoint("job-7", {"step": "draft"}, expected=0)
sent = a.handoff("job-7", "reviewer", expected=draft.version)
assert sent.owner == "reviewer" and sent.version == 2
```

As `reviewer`, read the reference and continue the checkpoint.

```python
from maple.durable import Database
from maple.durable.coordination import Coordination

b = Coordination(Database.from_env(), "team")
reference = b.read("reference")
assert reference is not None and reference.value == {"edition": 1}
job = b.work("job-7")
assert job is not None and job.owner == "reviewer"
b.checkpoint("job-7", {"step": "reviewed"}, expected=job.version)
```

Memory and work have separate key spaces. Reads return `None` for missing
keys. A present `Entry(version, value, owner)` can contain a JSON null value.
Memory has no owner. Each successful mutation returns the new entry and
advances its version by one. Only the current owner can update or transfer
existing work. A handoff preserves the value and advances the same version
as a checkpoint. Concurrent mutations from the same version have one winner.

- Workspace names match `[A-Za-z0-9_-]{1,100}`, keys match
  `[A-Za-z0-9_.:-]{1,128}`, and login names match `[a-z_][a-z0-9_]{0,62}`.
- Values use durable JSON limits, including 65,536 bytes before and after
  PostgreSQL normalization and a maximum depth of 32.
- Supply a nonnegative signed 64-bit integer for `expected`. Zero means create.
  Conflicts raise `DurableError` with code `STALE_VERSION`. Re-read before
  choosing whether to reapply. Repeating a successful write with the original
  version fails without appending another record.
- `FORBIDDEN` indicates an access or ownership failure. Check configuration
  for `UNTRUSTED_SCHEMA`, and inputs for `INVALID_OPERATION`, `INVALID_VERSION`,
  `INVALID_TEXT` or `INVALID_JSON`. Durable database and connection errors
  propagate. After an uncertain commit, inspect current state and ask the
  owner to verify version history before taking further action.

## Operational limits

Each operation has its own transaction. Fencing protects checkpoint updates
only. A previous owner can still act on external systems. There is no automatic
takeover or successor liveness guarantee. Plan recovery for unavailable logins.

The owner can inspect `maple_v1.coordination_versions` by workspace, kind,
item and version for the actor, owner and timestamp. Every version retains
its full value indefinitely. Budget storage, avoid secrets and include the
table in backups. To roll back clients, stop using the module and return to
the previous wheel. The additive objects and grants remain in PostgreSQL.
