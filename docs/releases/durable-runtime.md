# Durable runtime · local development build

2026-12-23 · Project Reviewer decision for feat/durable-runtime

**Approved for local synthetic evaluation. Public release held.** The
[brief audit](../qa/durable-runtime.md) documents A1–A6 with limits.
[Independent review](../reviews/durable-runtime.md), [QA](../qa/durable-independent.md)
and [security](../qa/durable-security.md) cover the local pilot.

## Packaging

Use a temporary git archive of the reviewed commit. Set VERSION and
maple.__version__ in that copy to 2.3.0.dev0+g followed by the short
commit ID. This additive feature is a minor development build. The
repository release version stays 2.2.0. Run uv build in the temporary
copy. Check both SQL files in the wheel and source archive, compute
SHA-256 checksums and install the wheel in a new Python 3.12 environment.
No registry upload, tag, push, merge or infrastructure changes.

The clean base wheel at 9860b6c imported without pg8000. Requesting a
database check returned the expected error. With the durable extra, the
guide's commands ran on a fresh database with existing private lab logins.
Recorded excerpts follow. Time excludes provisioning and dependency install.

```text
MAPLE v2.3.0.dev0+g9860b6c
{"error": "DURABLE_DRIVER_MISSING"}
{"installed": true}
{"version": 1}
{"post": 1}
(2, 1)
real	0m8.763s
```

## Rollback and hold points

Stop new durable traffic, drain workers, preserve the authoritative data
and reconcile every accepted receipt with its provider evidence. Run the
existing local application on its prior compatible version. Never replay
outstanding jobs on the local backend. Keep the matching durable wheel
available to finish existing workflows. The cold backup test validates a
same-version restore. It cannot establish downgrade compatibility.

Before any production recommendation, close the open tests listed in
[QA](../qa/durable-runtime.md), define retention and restoration policy,
complete the load and host-loss gates, run CI on the exact proposed release
commit and obtain separate authorization to publish. No G6 public sign-off.

## Recovery test update · 2026-12-23

The follow-up to 3997834 adds source-only test tooling, CI enforcement and
operator guidance. The wheel and Python runtime are unchanged. Use the
[updated QA report](../qa/durable-runtime.md) for the tested recovery
boundary. The drill scripts run from the full source checkout. There is
no database migration or production routing change to roll back.
