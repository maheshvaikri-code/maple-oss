# G5 security review of durable recovery drills

**Pass for local synthetic drills** · 2026-12-23 · Security Reviewer · baseline `3997834`

Reviewed both new drill modules, the durable workflow and its contract test against [the durable brief](../briefs/durable-runtime.md). No security blockers identified. This was a static review with dependency and credential checks. I did not start or access PostgreSQL, run the drills or execute GitHub Actions.

## Isolation and failure handling

The main risks are stopping an unrelated server, exposing trusted logins and accepting stale work. Both entry points generate private directories with `mkdtemp`, disable TCP listeners and reject host authentication. The shared command helper supplies argument vectors, a restricted environment and a 40-second timeout. Shutdown and promotion use explicit generated data directories. Socket renames stay within the partition lab. The replication configuration interpolates a generated primary path. Neither drill consumes an operator DSN.

Trust authentication assumes an isolated OS account with trusted binaries on PATH. Other processes under that account can act as the database owner. Retained clusters, logs and ledgers must stay private and synthetic. The stopped primary must remain fenced after promotion. These checks do not certify production identity or cross-host fencing.

The partition query binds the receipt ID. Other SQL is fixed. The JSON ledger contains three local receipts. Both drills require rejection of stale completion. The partition drill also checks stale renewal. The workflow invokes both modules with fixed commands under read-only repository permissions, without persisted checkout credentials, within the existing 15-minute job timeout.

## Evidence

Targeted regex scan of changed and untracked files including both drills and the partition report, plus outgoing patches, for private keys, token patterns, embedded URL credentials and literal secret assignments.

```text
credential candidates 0
outgoing commits 0 credential candidates 0
```

No dependency change. Audited all 23 existing pins directly. The local audit client emitted a LibreSSL compatibility warning and advised hashing the pinned requirements. The command exited 0. Final output follows.

```text
$ pip-audit --disable-pip --no-deps --strict -r tools/durable-ci.lock --progress-spinner off
No known vulnerabilities found
```
