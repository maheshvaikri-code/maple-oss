# Keyed ticket recovery with MAPLE and Temporal

2026-12-23 · [Delivery plan](../plans/durable-runtime.md) · [Executable comparison](../../benchmarks/durable_temporal.py) · [Provider](../../examples/durable_ticket.py)

**Both engines recovered the original update in all three paired trials.**
Each trial used a fresh database per engine, a one-worker crash and one
replacement. The provider recorded two calls with the same key and one
update. The provider enforced deduplication. These observations support the
native pilot's bounded recovery case. They do not establish a general
performance ranking or production failover guarantees.

## Method

One Apple M6 host with 12 logical CPUs and 16 GiB RAM on Darwin arm64,
Python 3.12.16. MAPLE source through 4c6b136. The paired runs always
started MAPLE first. Other local verification workloads were active. No
hosted model, remote database, pre-existing server or customer data.

Each coordinator classifies the same synthetic ticket with the fixture's
`_classify` function, checks the approval gate before starting a posting
worker, then approves once. That worker invokes `post_update` against an
independent SQLite file, commits the update, and exits with code 86 before
acknowledging completion. The harness verifies a single call and update
at this point. It starts a replacement in a new Python process. Success
requires the same update ID, category, stable key and exactly two calls
with one visible effect. The database and coordinator stay up throughout.

| Detail | MAPLE | Temporal |
|---|---|---|
| Local setup | PostgreSQL 17.12 on a private Unix socket, explicit schema installation, role grants and pinned workflow | Temporal CLI 1.11.0 dev server 1.33.0, loopback gRPC, SQLite persistence, Python SDK 1.38.0 |
| Approval | A separate reviewer login approves the observed revision | The coordinator signals the workflow after querying its category |
| Retry owner | One-second task lease and a replacement polling every 20 ms | One-second activity start-to-close timeout and a requested 1 ms initial retry interval |
| Provider key | MAPLE task ID | Workflow run ID and fixed activity ID |
| Result lookup | Poll status every 20 ms, then fetch the result | Await workflow result |

The Temporal case exercises a workflow signal only. It makes no comparison
of approval authorization or revocation. Both use a three-attempt limit.
The explicit retry interval is a request to the server. Actual
scheduler delay can differ. The Temporal workflow worker stays up while the separate
activity worker is replaced. MAPLE uses a classification worker followed by
the two posting worker processes. No coordinated retry between engines.

Setup measures local server initialization through readiness to submit,
including provisioning for MAPLE and workflow worker startup for Temporal.
It excludes tool downloads, installation and imports. Recovery starts when
the coordinator has observed the original process exit. It includes the
first ledger check, replacement startup, retry and result retrieval. It
excludes the final ledger check and shutdown. Observe both columns in the
context of their different timers, polling and server configurations.

## Observed output

Consecutive fresh pairs, selected JSON lines in execution order.

```jsonl
{"engine": "maple", "setup_s": 0.57, "recovery_s": 1.029, "result": 1, "calls": 2, "updates": 1}
{"engine": "temporal", "setup_s": 0.362, "recovery_s": 2.009, "result": 1, "calls": 2, "updates": 1}
{"engine": "maple", "setup_s": 0.575, "recovery_s": 1.063, "result": 1, "calls": 2, "updates": 1}
{"engine": "temporal", "setup_s": 0.151, "recovery_s": 2.01, "result": 1, "calls": 2, "updates": 1}
{"engine": "maple", "setup_s": 0.55, "recovery_s": 1.05, "result": 1, "calls": 2, "updates": 1}
{"engine": "temporal", "setup_s": 0.145, "recovery_s": 2.011, "result": 1, "calls": 2, "updates": 1}
```

All three PostgreSQL postmasters stopped and the Temporal dev servers
exited. Independent negative controls passed a ledger with only one call,
then a ledger with a different key and two updates. The oracle rejected
both.

```text
missing retry rejected: attempt count or effect key mismatch
duplicate update rejected: unexpected provider update
```

During development the harness initially signalled the first Temporal
worker to stop before its activity could run. Its unexpected normal exit
failed the check. The final harness requests graceful shutdown only from
the replacement. A preliminary trial after that correction used a
one-second initial retry interval. Its timings are excluded above.
Black, isort, Flake8 at 88 columns and strict mypy passed on the final file.

## Reproduction and dependency review

Use a non-root account with PostgreSQL 17 tools and a verified
[Temporal CLI release](https://github.com/temporalio/cli/releases/tag/v1.11.0)
on PATH. The Darwin arm64 archive matched the official SHA-256 digest
`ee09e808724092234551f530452f578e26622813b69815bb6af202f3dd7f31c2`.
The CLI is MIT licensed. Its repository advisory endpoint listed zero
advisories at verification time. The binary includes a Go server and UI.
The UI was disabled. No binary vulnerability scan of embedded Go modules
was performed. Keep this development server on a trusted local host.

The [Temporal Python SDK](https://pypi.org/project/temporalio/1.38.0/)
provides the native bridge, activity execution, server lifecycle and
workflow protocol for the reference implementation. Published December 9,
2026, MIT. The other isolated pins are nexus-rpc (MIT), protobuf (BSD),
types-protobuf (Apache-2.0) and typing-extensions (PSF, already in the CI
lock). No MAPLE runtime dependency was added for these comparator
tools. The SDK uses a platform-specific wheel. The isolated environment
contained 27 packages across both sets of pins. A strict pip-audit of
the resolved Python versions reported `No known vulnerabilities found`.

From a source checkout with uv and Python 3.12 available, create a
separate environment. Keep the verified CLI and PostgreSQL programs on
PATH. The command uses a clean environment and a private home.

```sh
lab=$(mktemp -d /tmp/maple-reference.XXXXXXXX)
uv venv --python 3.12 "$lab/venv"
uv pip install --python "$lab/venv/bin/python" --only-binary=:all: --no-deps \
    -r tools/durable-ci.lock temporalio==1.38.0 nexus-rpc==1.6.0 \
    protobuf==7.37.1 types-protobuf==7.37.0.20261223
uv pip check --python "$lab/venv/bin/python"
env -i HOME="$lab" PATH="$PATH" "$lab/venv/bin/python" -m benchmarks.durable_temporal
```

Each run retains the stopped databases and synthetic ledgers under the
private /tmp path printed at startup. No opaque-provider comparison,
independent hosts, scheduler saturation or database-loss comparison was
performed here.
