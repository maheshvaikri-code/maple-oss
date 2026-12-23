# Recovering an agent’s work

Use the optional PostgreSQL runtime when an agent needs to recover context
or an outstanding request after losing its process. The preview includes
three independent APIs. They share database logins, workspace grants and
a database authority. Each operation commits separately.

| Need | API | What the caller must retain |
| --- | --- | --- |
| Resume a shared conversation | [SharedContext](shared-context.md) | Workspace, session name, turn IDs and expected versions |
| Submit a request and find its reply | [Exchange](durable-exchange.md) | Workspace, sender login, recipient, submission key and original body |
| Recover a checkpoint after a grant is removed | [Succession](succession.md) | Authorized successor login, workspace and a rule provisioned for the assignment |

This is an opt-in path. Existing Agent calls and mailbox adapters still use
their original delivery and persistence contracts. A durable request is
a retained communication record. It does not schedule a workflow, lock
a handler or deduplicate a provider's external side effects.

## Run a recovery drill from the kit

Use a non-root lab account with Python 3.12 and PostgreSQL 17 client and
server tools on PATH, including initdb and pg_ctl. From the extracted
kit directory in a fresh virtual environment, run the following commands.
The lab uses synthetic data, private local sockets and fresh temporary
storage. The data directories are retained under /tmp for inspection.
The drill does not require a running server or a broker.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl pg8000 pytest pytest-asyncio
mkdir verification
tar -xzf source.tar.gz -C verification tests tools pyproject.toml
cd verification
MAPLE_TEST_HARNESS_DRILL=1 python -m pytest -q -o addopts= -rs \
  tests/durable/test_state_continuity.py::test_cold_restore_preserves_grants_pending_mail_and_succession
```

Require one pass with no skips. The drill starts a new PostgreSQL cluster.
One worker writes conversation state, a shared fact and a checkpoint, then
submits a request and discards the response. The administrator provisions a
successor and removes the original coordination grant. The original login
keeps its independent request permission.

The drill stops the original database before copying it. On the restored
copy it checks the original request ID, access decision and checkpoint
before starting the successor. The successor recovers the checkpoint,
continues the conversation, finishes the checkpoint and replies. The
original client resubmits its unchanged request and recovers the result.
The test also checks that the old login cannot read the checkpoint.

## Operational boundary

Install the base durable schema, coordination, succession and exchange
before granting access. Each capability exposes a different data set.
Review legacy grants first. Reserve `continuity_mail` and `coordination`.
Both are worker capabilities and permit registry participation. Never
recycle database login names, including after role deletion. Retained
requests, versions and succession rules refer to these names. A newly
created namesake could inherit access when granted the same capability.
Disabling a login does not itself terminate existing sessions or remove a
grant. Revoke access explicitly and verify session termination. Keep sensitive conversations in separate
authorized workspaces. Retain an independent record of accepted requests
and external effects. Never use a lack of notification as evidence of
failure. Reconcile receipts and ownership before resuming after restoration.

The drill exercises a consistent stopped copy on one machine. It cannot
prove zero data loss after a host failure. It does not test automatic
primary election, multiple regions, active certificate revocation or
immutable audit storage. See the [delivery plan](plans/state-continuity.md)
for enterprise work still required.
