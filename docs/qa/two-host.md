# Mac and KVM verification · 28cd905

23 December 2026, Central time · [Operator procedure](../two-host.md) ·
[Work history](two-host-history.md) · [Coverage and open risks](enterprise-coverage.md)

## K1 through K3

The Mac sender and Linux worker shared a single temporary database on the
KVM. Each worker command started a real process. The task echoed a marker
and the mailbox returned a synthetic reply. No model provider, permanent
agent service, separate VM per agent or live business workflow participated.
Messaging used the durable Exchange. Secure NATS had separate local tests.
AgentInbox and WorkBox applications were outside this exercise.

The client used the pinned wheel and site tools from the same snapshot.
Linux x86_64 reported Python 3.14.4, pg8000 1.31.8 and PostgreSQL 18.7.
The host collector used the standby compatibility profile. The lab ran
one primary. No three-host gate was issued. With fsync, synchronous_commit
and full_page_writes on, a private SSH forward carried verified PostgreSQL
TLS with SCRAM. The operator checked one queued run and one pending request
before immediate lab database shutdown. The client observed unavailability.
On restart the owner compared the workspace with the pre-stop digest before
dispatch. The sender verified original IDs before and after replay. The owner
checked independent client receipts, five grants and row counts, withdrew
one mail grant and detected exactly the grant discrepancy.

Selected pair log lines in order, with timings in seconds

```text
workflow submit 1 0.278 s {"error": "DATABASE_UNAVAILABLE"}
workflow submit 0 0.742 s
exchange send 0 0.419 s
workflow verify 1 0.321 s {"error": "NOT_COMPLETE"}
exchange verify 1 0.401 s {"error": "NOT_COMPLETE"}
workflow verify 1 0.147 s {"error": "DATABASE_UNAVAILABLE"}
{'recovered': True, 'elapsed': 1.437}
workflow verify 0 1.069 s
workflow replay 0 0.991 s
workflow verify 0 0.707 s
exchange verify 0 0.603 s
exchange send 0 0.312 s
exchange verify 0 0.261 s
{'counts': [1, 1, 1, 1], 'revoked': True, 'policy_change_detected': True}
exchange verify 1 0.244 s {"error": "FORBIDDEN"}
workflow verify 0 0.643 s
{'no_credentials_in_lab_log': True}
{'stopped': True}
{'cpu_usec': 20279190, 'peak_bytes': 228630528, 'oom_kill': 0, 'load': 4.6142578125}
lane complete 46.61 seconds
```

The first refusal used a wrong password. The second DATABASE_UNAVAILABLE
occurred during the outage. Counts are runs, tasks, mail requests and
answered requests. The final successful workflow verification after
FORBIDDEN checks grant isolation. The credential check searched the lab
PostgreSQL log for both disposable passwords. These are single observations
on memory-backed storage. They cannot establish availability targets,
power-loss durability or cross-host failover.

## Mac regression and independent variants

Darwin arm64, Python 3.12.16, PostgreSQL 17.12, NATS 2.10.29. Ran
`python -m pytest tests --junitxml=mac.xml -q -o addopts= -rs --tb=short`
with disposable PostgreSQL, loopback NATS and harness drills enabled.
The XML includes one row per main case. Five subtests appear in the summary.

```text
3080 passed, 7 skipped, 5 subtests passed in 315.98s (0:05:15)
```

The driver-absent suite passed 5 cases and a protobuf-enabled core run
passed 51. Those variants covered two driver-dependent and three protobuf
skips. Two cases remain inapplicable to transports that declare no policy
enforcement. The full run included 297 durable cases and 186 mailbox cases.
Separate checks overlap and must not be added to the full regression.

| Additional run | Observed result |
| --- | --- |
| Guide rehearsal | 57 passed in 6.14s |
| Focused checkout, Python 3.12 | 89 passed in 12.36s |
| Focused checkout, Python 3.11 | 89 passed in 11.96s |
| Installed wheel | 89 passed in 11.66s |
| Installed source distribution | 89 passed in 12.22s |
| Python 3.8 | 60 tests collected only |
| Independent QA | 89 passed in 11.14s |
| Security review | 89 passed in 12.21s |

Code review and independent evidence are in [G4](../reviews/two-host.md),
[G5 security](two-host-security.md) and [G5 QA](two-host-independent.md).
The primary static checks reported 11 files unchanged, zero lint findings
and mypy success on 135, 6 and 3 source files. The editable project was
excluded from the local dependency vulnerability lookup. The pinned Linux
packages and two additional optional test packages returned no known
vulnerabilities at audit time. See the security review for boundaries.

## Additional Mac fault drills

Run `python -m tools.durable_NAME_drill` from the snapshot, substituting
each name below. Upgrade requires the isolated 3997834 pilot executable
via `--previous-cli`. All seven completed. Selected output follows.

```text
[tls]
verified sender TLSv1.3
verified runner TLSv1.3
submitter and worker grants separated
wrong CA refused: DATABASE_UNAVAILABLE
wrong hostname refused: DATABASE_UNAVAILABLE
swapped password refused: DATABASE_UNAVAILABLE
SCRAM rejection confirmed, no logged passwords, server stopped
[partition]
reconnected renew_task refused: STALE_LEASE
reconnected finish_task refused: STALE_LEASE
takeover through completion: 3.087s
first worker renewal failed: DATABASE_UNAVAILABLE
lease history: [('one', 1), ('two', 2)]
2 keyed calls, 1 provider update, 1 recovered result
server stopped
[commit_loss]
sender connection overrides error-only role messages
new submission: COMMIT_UNCONFIRMED, one local row
offline replay: COMMIT_UNCONFIRMED, history unchanged
online replay: original receipt and history on both servers
one eligible task, one verified result
both servers stopped
[replication]
synchronous streaming confirmed, standby refused admission
former primary refused admission: UNSAFE_SOCKET
3/3 receipts reconciled after 0.279s
3/3 results, stale write refused after 3.159s
both servers stopped
[identity]
active write denied and session terminated
former writer stopped and admission refused
promoted peer verified both receipts and replacement login
[restore]
PostgreSQL 17.12 fsync=on synchronous_commit=on full_page_writes=on Unix only
offline submission refused: UNSAFE_SOCKET
restart through first result: 0.163s
negative control: receipt mismatch, keep workers stopped
restore through reinstall and reconciliation: 0.258s
last admission to reconciliation: 0.513s
2/2 receipts matched before and after reinstall, 0 missing, 0 extra
queued task completed after reconciliation, both servers stopped
[upgrade]
MAPLE v2.3.0.dev0+g3997834
old schema refused: SCHEMA_UPGRADE_REQUIRED
stalled work detected 31.421846
stalled work detected 32.441469
old worker on upgraded authority completed, alert cleared
upgraded authority verified both receipts
rollback blocked: receipt mismatch, keep workers stopped
old schema refused: SCHEMA_UPGRADE_REQUIRED
in-place downgrade refused without changing receipts
authoritative results intact, all servers stopped
```

In a separate local `python -m tools.nats_restart_drill` run, the client
buffered valid traffic during a broker restart and isolated invalid input.

```text
one invalid message isolated, three queued messages received in order
reconnect stopped, fresh client received the fourth message
```

This tests client reconnect behavior. It gives no assurance of broker
persistence or immediate revocation of existing sessions. See the
[rotation finding](enterprise-rotation.md).

## Linux coverage and K4 resource checks

The selected matrix comprises every case under tests/durable and
tests/core plus tests/test_site_preflight.py and tests/broker/test_secure_nats.py.
The packaged qa/results.csv preserves completed Mac and Linux XML rows
including the initial failure. The case index is one-based per test
function per attempt. Parameter values are omitted. Counts across attempts
overlap. Interrupted attempts, focused variants and stand-alone drills are
recorded separately here.

- linux1 ran the combined matrix and timed out after 155 seconds.
- linux2 ran durable archive through inventory alphabetically, core,
  preflight and secure NATS. The failure was
  `ModuleNotFoundError: No module named 'nats'`.
- linux3 ran durable load_harness through site_handoff and timed out
  after 165 seconds. Neither timeout counts as a completed suite.
- linux4 reran site_exchange, site_handoff, core serialization and secure
  NATS with both optional drivers. The unchanged handshake regression and
  all three previously skipped protobuf tests passed.
- linux5 selected durable load_harness through shared_context.
- linux6 selected durable site_workflow through workflows.

The linux6 collection error came from an omitted helper in the restricted
bundle. linux7 restored that helper, collected 75 cases and passed all five
site workflow tests before timing out during statistics. linux8 selected
all six remaining files, including the short light-load test. linux9
isolated site_workflow. No test expectation or production setting changed.

| Attempt | Pytest outcome or intervention | CPU seconds | Peak bytes | 1 min load |
| --- | --- | ---: | ---: | ---: |
| linux1 | 155 s timeout | 86.707 | 349577216 | 4.96 |
| linux2 | 1 failed, 241 passed, 7 skipped in 71.90s (0:01:11) | 51.035 | 314245120 | 6.11 |
| linux3 | 165 s timeout | 93.250 | 292155392 | 5.85 |
| linux4 | 50 passed, 3 skipped in 63.04s (0:01:03) | 52.520 | 286171136 | 6.92 |
| linux5 | 75 passed, 3 skipped in 105.39s (0:01:45) | 67.576 | 276217856 | 6.60 |
| linux6 | Collection error | 18.913 | 249708544 | 5.66 |
| linux7 | 165 s timeout | 93.340 | 307015680 | 6.84 |
| linux8 | 69 passed, 1 skipped in 120.78s (0:02:00) | 78.348 | 305369088 | 8.89 |
| linux9 | 5 passed in 112.66s (0:01:52) | 77.230 | 288342016 | 7.70 |

The final comparison used the last completed XML outcome per full case ID.
The linux6 module collection error is retained separately. The 3,543 CSV
rows include repeated cases, one failure and one collection error.

```text
Linux latest Counter({'passed': 397, 'skipped': 9})
expected 406 missing 0 extra 0
All skipped Linux cases passed on Mac
```

Six Linux skips require the separate PostgreSQL 17 lab or opt-in drill
fixtures. Three require nats-server. All nine passed on the Mac. The KVM
real restart covered a single PostgreSQL 18 primary. Multi-node database
promotion and live NATS authentication were only exercised locally.

Every lab reported shutdown and zero OOM kills. CPU and peak usage are
unit counters near exit. Load is host-wide. At 04:18:11 UTC on December
24 the unit was gone. The client had already waited for the SSH process
owning its loopback forward. The Mac process check found no trial SSH.

```text
LoadState=not-found
ActiveState=inactive
Result=success
trial ssh processes 0
```

The next qualification requires independent fencing, a matching standby,
external reconciliation and representative workload targets. The local
Linux host and 24-hour full-rate soak were deferred. The nine tracked
enterprise risks remain open. This trial offers no production sign-off.
