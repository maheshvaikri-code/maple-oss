# Persistent pool qualification · December 23, 2026

Mac only. No Linux host access, service installation, VM provisioning
or 24-hour soak. [Brief](../briefs/agent-pools.md) · [Architecture](../adr/181-agent-pools.md)
· [Guide](../agent-pools.md) · [Site preparation](../plans/pool-site.md).

## Change and verification history

1. 58a7d66 fixed scope and delivery criteria. c44c3ce added the opt-in
   pool. 1861e8a exercised real multi-process dispatch. Initial unit tests
   passed after correcting a context-manager mock signature. Initial
   regression returned 3103 passes and 7 skips, yet missed the P1 race.
2. [G4 review](../reviews/agent-pools.md) forced the second executor thread
   to fail. The first thread had already polled. The regression failed
   before correction. 158820b added a gate across submissions, released
   after stop on failed startup. The same probe observed zero polls and
   both withdrawals. [Independent QA](agent-pools-independent.md) and
   [security](agent-pools-security.md) verified the fix. Both reviews
   apply to the same runtime shipped in the final candidate.
3. Strict mypy flagged untyped test fixtures. f29a873 added test annotations.
   No runtime change. The first offline install used a cache without
   pg8000. Selected the populated local cache and rebuilt both formats
   in isolation. The Mac kit now includes its own dependency wheels.
4. Source snapshot f29a873, build 2.3.0.dev0+gf29a873, Python 3.12.16.
   Installed each distribution in its own environment outside the repo.
   Ran pool, worker, site handoff and preflight tests with PostgreSQL 17
   and the private drill enabled. Wheel then source distribution output

```text
MAPLE v2.3.0.dev0+gf29a873
98 passed in 4.75s
MAPLE v2.3.0.dev0+gf29a873
98 passed in 4.56s
```

## P1–P3 operational checks

Two spawned processes under distinct PostgreSQL logins each held two
tasks concurrently. A fifth task stayed queued through both drains.
A replacement process finished that same task. The test checked each
principal, PID, result, registration and withdrawal.

Additional installed-wheel checks used fresh local clusters. First,
deny a worker before grant. Start two slots with a one-second task lease
and a 30-second registration lifetime. Wait beyond the registration
lifetime between batches, then request drain. Selected output

```text
unauthorized pool refused
batch 1 8/8 exact results
two registrations survived 32s idle with 30s registration TTL
batch 2 8/8 exact results
zero registrations after drain
```

Next, exit the entire child process with code 86 inside a handler. Check
the original lease remains, then start a two-slot replacement with another
prefix. Allow the two-second lease to expire naturally. Check the original
effect key on every retry and resubmit the same key. The opaque operation
must require intervention. No external provider was contacted.

```text
pure succeeded replacement calls 1 original receipt retained
keyed succeeded replacement calls 1 original receipt retained
opaque needs_reconciliation replacement calls 0 original receipt retained
```

## P4 private kit and offline preparation

Twenty-two pinned Mac dependencies were checked with pip-audit using
explicit versions and no dependency expansion. Installed into a third,
fresh Python 3.12 environment using pip with indexes disabled and only
the packaged wheels. The same 98-case selection passed again. Collected a
fresh local observer report. As a negative control, supplied that report
for all three roles. The validator rejected it with exit 1 as required.

```text
No known vulnerabilities found
No broken requirements found.
98 passed in 3.84s
{'role': 'observer', 'version': '2.3.0.dev0+gf29a873', 'arch': 'arm64', 'python': '3.12'}
Preflight rejected. Check wheel, host requirements and report freshness.
```

No host fingerprint is included. Fresh independent reports are required
during the actual trial. The [site plan](../plans/pool-site.md) records
operator constraints, deadlines, production protection, fencing and stop
conditions. Neither remote dispatch nor independent failover was attempted.
The previous build's KVM results do not qualify this wheel.

## Static checks and regression

Black and isort checked the three new Python files. Flake8 reported zero
under the project settings. Bandit at medium severity and above exited 0.
Strict test typing and package typing returned

```text
Success: no issues found in 136 source files
Success: no issues found in 2 source files
```

For both post-fix snapshots the full Mac test command used fresh local
PostgreSQL and loopback NATS instances, isolated ports, the private drill
flag and pytest with addopts cleared. The asynchronous fixture scope
deprecation warning remains. The installed editable project was excluded
from the local package audit.

Output for 158820b followed by f29a873

```text
3104 passed, 7 skipped, 5 subtests passed in 310.15s (0:05:10)
3104 passed, 7 skipped, 5 subtests passed in 322.27s (0:05:22)
```

Two skips exercised separately with NATS driver absent (5 passed in
0.02s), three with protobuf present (51 passed in 0.04s). Two transport
policy cases remain inapplicable for transports without that capability.
The kit's qa/results.csv holds the final main test rows with parameter
values replaced by per-function case indices. Subtests are summarized
above. Focused and variant counts overlap the main suite.
