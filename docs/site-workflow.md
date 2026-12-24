# Qualify one synthetic durable workflow

Use Python 3.11+ with the durable extra and the same pinned site tools on
each host. Use only an isolated test authority. The observer retains the
exercise ID, expected identities, marker and original receipt independently.
Use nonpersonal test logins and a synthetic marker. These values enter the
durable record. A marker identifies a registration, and cannot attest to a
physical host or an independent failure domain.

## Prepare one workspace

Use the preflight exercise ID (32 lowercase hex digits). For a standalone
local test, generate it once with
`export EX=$(python -c 'import secrets; print(secrets.token_hex(16))')`.
Share that same value with each participant.

Each host owner configures `MAPLE_PG_USER` and `MAPLE_PG_DATABASE` locally.
For TCP, set `MAPLE_PG_HOST`, optionally `MAPLE_PG_PORT` and `MAPLE_PG_CA`.
The client verifies the TLS certificate and hostname. For a local lab,
use only `MAPLE_PG_SOCKET` pointing to the absolute socket file in a private
owner-only directory. Provide any `MAPLE_PG_PASSWORD` through the local
secret manager. Never forward credentials or put them in arguments.

On a migrated test database with two existing dedicated login roles, the
fixture owner alone can prepare a fresh workspace as follows. The site
tool has no provisioning command. Keep the owner session separate.

```sh
python - <<'PY'
import os
import re
from maple.durable import Database

exercise = os.environ["EX"]
if not re.fullmatch("[0-9a-f]{32}", exercise):
    raise SystemExit("Check EX")
db = Database.from_env()
workspace = "site_" + exercise
db.define(workspace, "site_echo", "1", [[{"name": "echo", "policy": "pure"}]])
db.grant("sender", workspace, "submitter")
db.grant("runner", workspace, "worker", "site_echo@1")
PY
```

Reserve this workspace for this exercise alone, with only these grants and
one submission. Workers claim by workspace, workflow version and action.
A mismatched task ID or payload fails the handler *after* claim and can
consume a retry. Stop and inspect any mismatch before further work.

## Run independent processes

Define this shell function in both the client and worker sessions. Set
`EX` to the observer's recorded value in each. Keep the arguments identical.

```sh
site_step() {
    python -m tools.site_workflow "$@" --exercise "$EX" \
        --client sender --worker runner --marker node_a
}
```

1. As `sender`, run `site_step submit`. Retain the JSON `run_id` and
   `task_id` with the observer. The submission key is the exercise ID.
2. As `runner`, set `TASK_ID` from that receipt and run
   `site_step work --task-id "$TASK_ID"`. Confirm the returned task ID.
   This polls once and withdraws the registration.
3. As `sender`, set `RUN_ID` from the original receipt. Run
   `site_step replay --run-id "$RUN_ID"` against the test writer. It checks
   completion, the worker login, marker and exact echo before resubmitting
   the same key and checking the returned run ID. Replay writes WAL.
4. As `sender`, run `site_step verify --run-id "$RUN_ID"` for a read-only
   check using status, history and result. Compare both returned IDs from
   steps 3 and 4 with the original. Preserve reports and discrepancies.

Success exits 0 with JSON on stdout. Invalid arguments exit 2 and operational
failures exit 1 with an `error` code on stderr. Use standalone `--help`.
For `NO_WORK` or `NOT_COMPLETE`, check the exercise and receipt before
retrying. For `FORBIDDEN`, check the target, grants and receipt. Stop on
any identity, result or receipt mismatch. A connection failure or
`COMMIT_UNCONFIRMED` leaves the write outcome uncertain. Inspect the test
authority and resolve an ambiguous submission using the exact original
arguments on the confirmed writer. Never infer failover readiness from
this check alone.
