# G5 security review of enterprise operations

**Signed off for private synthetic qualification at 8701628.** The original review of 5bea4cd..f8d03f5 against the [brief](../briefs/enterprise-operations.md) and [ADR 218](../adr/218-enterprise-operations.md) identified two blocking defects. Both are closed. This review covers local behavior only.

## Findings and retest

1. **High, closed in aff00f0.** SharedQuota trusted unrelated balances and discarded malformed usage at rollover. A local transaction stub with an unrelated negative balance admitted a request. The patch validates every persisted scope, label and positive integer balance against policy before charging or resetting. I verified seven malformed cases across current and expired windows for both initialize and consume using a transaction stub. The live PostgreSQL fixture is a separate QA check.
2. **High, closed in 8701628.** SQLite silently ignoring the clock update during rollover allowed two admissions with a one-unit budget. I reproduced this with an in-memory database and an ignored update. The patch checks affected rows for expiry, clock and cardinality changes. The new regression tests confirm rollback and preservation of the original usage and clock on repeated faults.

Observed output, in order, from the original shared and local probes, the fixed shared probe, and the fixed operations suite (`python -B -m pytest -o addopts='' -p no:cacheprovider -q tests/operations`) follows.

```text
malformed unrelated balance, delay: 0
delay 0
delay 0
rejected invalid state 28
52 passed in 1.05s
```

## Boundaries and assumptions

Authenticated host identities select budgets. The HTTP changes preserve authentication before admission. Locally generated identifiers, fixed telemetry fields, bounded metric dimensions and sanitized failures limit exposure. SQL values are bound. Snapshot input is bounded and validated, and HTML output uses fixed or escaped values with scripts blocked. No new shell execution, unsafe object loading, automatic effect retry or network exporter was introduced.

Hosts must keep storage private, dedicate a recorder to each trust domain, provide bounded callbacks and protect the PostgreSQL writer. Observe export checks the destination tenant, but a recorder shared across tenants would mix their events. SQLite initializes a new budget if its file is absent at startup. Operators must preserve the file across restarts.

## Secrets and dependencies

Pattern scans for private keys, token forms, credential URLs and literal secrets yielded four existing example or fixture files in the working tree. Manual review found placeholder JWT text, example.test URLs and an example access key. The follow-up commit scan through 8701628 also returned zero candidates.

```text
git log -p 5bea4cd..f8d03f5 candidates 0
git diff 5bea4cd..f8d03f5 candidates 0
```

No dependency changes. The offline pip-audit cache check for the installed Python environment returned the following. This does not establish current live advisory status.

```text
installed 91 matched 91 oldest 2026-12-25 02:33:02+00:00 newest 2026-12-25 02:33:03+00:00
unmatched []
cached findings []
```

## Privacy follow-up at 965a1e8

**G5 sign-off extended to 965a1e8 for the same private scope.** This supersedes the earlier recorder-sharing caveat for Boundary construction. Recorder binding now serializes tenant assignment and rejects different tenants and pre-existing anonymous history. The boundary exposes read-only tenant and recorder properties. Nested calls inherit a trace only inside the same boundary instance, and returning from another boundary restores the parent context. No new fields, dependencies or network behavior were introduced.

Direct calls to Recorder.record still rely on trusted producers because the frozen event format has no tenant field. Hosts must isolate sinks, exporters and snapshot files. The operations suite, an eight-tenant concurrent binding check and a nested same-tenant check across distinct boundaries produced the following.

```text
53 passed in 1.05s
simultaneous tenant bindings accepted 1
distinct traces across same-tenant boundaries 2
```
