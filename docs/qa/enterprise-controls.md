# Enterprise controls qualification · December 24, 2026

[Acceptance plan](../plans/enterprise-controls.md) · [Code review](../reviews/enterprise-controls.md) · [Security](enterprise-controls-security.md) · [Independent QA](enterprise-controls-independent.md) · [Private kits](../releases/enterprise-controls.md)

## Work history

| Revision | Evidence and decisions |
| --- | --- |
| f4a47df | Isolated the six packages. Baseline rollback blocked an incomplete snapshot. The earlier integration selection passed 664 tests. |
| f64b996, a8e9fc0, 5ced106 | Exercised disposable promotion, TLS session eviction and a persisted conditional decision followed by one keyed action. |
| abfffca, 7f8cdca, b460691, eb95032 | Added coverage checks, custody, compatible worker rollback and a bounded receiver spool. The initial selection reported 751 passes. A local shell wrapper then failed assigning to zsh's read-only status variable. |
| 9bb191a, 0f97aa3 | Independent review showed invalid receipt IDs stopped a healthy source. Independent QA saw a late TLS rejection log. Five new regressions failed before correction. Shared validation now precedes the one-shot claim, unsupported hosts refuse control, and each failed login waits for exactly one new server rejection. No login retry. |
| 52b06b7, ded1614 | Auditing mixed hashed and unhashed requirements failed locally. Switched to an isolated auditor reading installed versions while retaining the broker download checks. Formatted the guard test. |
| 34ed289 | Cut a separate qualification commit with parent b693e53. Published only the reviewed 128-file delta including runtime prerequisites, test inputs and read-only workflow. Excluded private history, QA records, application inputs and mailbox extensions. |

## Local verification

Mac arm64, Python 3.12.16, PostgreSQL 17.12 on disposable Unix sockets,
NATS 2.10.29 on loopback. The initial regression was already running
when the fixes landed. The second run used frozen source at ded1614 with
the harness drill enabled. Only the second run is acceptance evidence.
No tests were retried to satisfy a pass threshold.

```text
3300 passed, 7 skipped, 5 subtests passed in 321.85s (0:05:21)
22 passed, 1 warning in 0.39s
29 passed in 0.06s
All done! ✨ 🍰 ✨
16 files would be left unchanged.
0
Success: no issues found in 16 source files
Success: no issues found in 144 source files
```

The second and third summaries are separate, overlapping configurations.
Two cases require an absent driver and three need protobuf. Two others
apply only to transports claiming security enforcement. Python 3.8 emitted
a cryptography deprecation warning. Pytest also warned about the default
async fixture loop scope. Changed files passed Black, isort, Flake8 and
mypy. The final mypy line covers the package.

The public tree was exported into a separate directory. The final four
workflow steps ran locally against that export with the installed services.

```text
============================= 756 passed in 35.64s =============================
tests=756 skipped=0
```

## Installed wheel and recovery

A clean offline Mac environment exercised the six new modules. The test
source directory excluded the library to avoid importing the checkout.
Selected output follows. SSL shutdown also emitted eof_received notices.

```text
a1a23d5751267bf9934687ae946c77d035bb4c601e9cfbe5bb24deb81dfb720d  maple_oss-2.3.0.dev0+gded1614-py3-none-any.whl
No broken requirements found.
MAPLE v2.3.0.dev0+gded1614
.............                                                            [100%]
85 passed in 0.71s
waiting for server to shut down.... done
server stopped
PostgreSQL 17 frozen with one completed and one queued run
negative control: receipt mismatch, keep workers stopped
MAPLE v2.3.0.dev0+ge40f6ea processed 1 then 0, both receipts, results and histories verified
worker rollback complete, authority stopped
refused STALE_REQUEST
writer excluded, receipt and fork verified in 0.274s
refused AUTHORIZATION_CONSUMED
synchronous replacement verified, 1/1 results, all servers stopped
2 brokers rotated, 4 sessions evicted, 4 retired logins rejected, 2 fresh deliveries
stale trust on broker 2 detected, both brokers stopped
```

In a separate upgrade exercise, the pilot CLI checked an older snapshot
and a disposable downgrade copy. The latest authority retained all results.

```text
MAPLE v2.3.0.dev0+g3997834
old schema refused: SCHEMA_UPGRADE_REQUIRED
stalled work detected 31.427441
stalled work detected 32.44649
old worker on upgraded authority completed, alert cleared
upgraded authority verified both receipts
rollback blocked: receipt mismatch, keep workers stopped
old schema refused: SCHEMA_UPGRADE_REQUIRED
in-place downgrade refused without changing receipts
authoritative results intact, all servers stopped
```

The extracted Mac kit's own instructions also passed 13 smoke checks
and all three live commands using the included predecessor. The Linux
x86_64 wheelhouse resolved offline to 24 packages targeting CPython 3.14
from a Mac 3.12 interpreter. Native Linux 3.14 installation remains unverified
for this build. No production database, operator archive, cloud VM or
customer workload participated. The full-rate 24-hour soak stays deferred.

## Hosted Linux qualification

[GitHub Actions run 51677812628](https://github.com/maheshvaikri-code/maple-oss/actions/runs/51677812628)
completed successfully from 22:23:53 to 22:25:34 UTC on December 24.
The Ubuntu 24.04 runner used Python 3.12 and PostgreSQL 17. The checked
[commit](https://github.com/maheshvaikri-code/maple-oss/commit/34ed289115fe08083366d1411a39e377544f4b88)
has the same tree as the local 756-case rehearsal. Repository main remained
at b693e53. These tests overlap the Mac regression. The live worker rollback
used the Mac kit. Linux exercised its admission and history unit tests.
Selected hosted step output follows.

```text
No known vulnerabilities found
writer excluded, receipt and fork verified in 0.264s
synchronous replacement verified, 1/1 results, all servers stopped
2 brokers rotated, 4 sessions evicted, 4 retired logins rejected, 2 fresh deliveries
stale trust on broker 2 detected, both brokers stopped
============================= 756 passed in 50.10s =============================
tests=756 skipped=0
```
