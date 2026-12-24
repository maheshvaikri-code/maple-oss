# Persistent pool trial · 23 December 2026 CST

[Brief](../briefs/pool-trial.md) · [Review](pool-trial-security.md) ·
[Local promotion](pool-trial-promotion.md) · [Three-host plan](../plans/pool-site.md)

## What ran

The Mac used the installed f29a873 wheel as the sender. A disposable Linux
KVM lab ran PostgreSQL 18.7 and a one-slot pool as a separate child process.
Both used the same pinned MAPLE wheel. One transient job ran at a time.
No aroora access, shared service changes, new public listener, physical
KVM promotion or full-rate soak. The standby label below identifies a
compatibility probe only. The Linux cluster had one primary.

T1 ran twice with two local PostgreSQL 17 clusters on the Mac. Missing
fence confirmation and incomplete or conflicting receipts prevented
readiness. A matching receipt and replay watermark permitted the controlled
lab promotion. The new writer retained the queued task. One pool completed
it and withdrew. Replaying returned the original IDs. This exercised local
recovery logic without establishing independent infrastructure fencing.

## T2 · Cross-host continuity

At 23:17 the designated KVM reported one-minute load 6.02, 42,272,856 KiB
available and the test unit absent. Each admission rechecked hostname,
load below 10 and available memory of at least 4 GiB. The transient unit
used a dynamic identity, half a CPU, 512 MiB RAM, swap disabled, 48 tasks,
256 MiB private scratch, loopback-only IP access and 240 seconds maximum
runtime plus stop timeout. A pinned SSH forward carried verified TLS and
SCRAM. The client and workers used distinct logins. All payloads were
synthetic. The owner and worker shared one disposable OS account.

At 23:18:52 the observer submitted two tasks. A six-second task lease gave
a 30-second registration lifetime. After a pause longer than that lifetime,
the original process was still running and registered. Two further tasks
completed. Drain required successful worker exit and empty discovery.
The Mac then submitted a fifth task, checked it was queued, and started
a replacement. For each task the observer checked the exact payload,
worker ID, effect key and run ID on replay. The final counts are runs,
tasks and successful runs, in that order. Selected output

```text
{'python': '3.14.4', 'driver': '1.31.8', 'maple': '2.3.0.dev0+gf29a873', 'pg': 'postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1)'}
{'preflight': {'role': 'standby', 'arch': 'x86_64', 'system': 'Linux', 'python': '3.14', 'postgres': '18.7', 'version': '2.3.0.dev0+gf29a873'}}
{'durability': ['on', 'on', 'on', '127.0.0.1']}
{'ready': 'first'}
verified result, effect key, agent and replay 1 first
verified result, effect key, agent and replay 2 first
{'idle_seconds': 32.04}
verified result, effect key, agent and replay 3 first
verified result, effect key, agent and replay 4 first
{'drained': 'first'}
{'ready': 'next'}
verified result, effect key, agent and replay 5 next
{'drained': 'next'}
{'counts': [5, 5, 5], 'distinct_processes': True, 'no_credentials_in_lab_log': True}
{'stopped': True}
{'cpu_usec': 35165110, 'peak_bytes': 230473728, 'oom_kill': 0, 'load': 7.13623046875}
lane complete 101.184 seconds
```

The first invalid login returned a generic client error. Following security
review the separate 23:20:38 exercise required the server log to confirm
a password authentication failure for the synthetic sender. A valid
submission then succeeded. Removing its grant blocked another submission.
The owner checked that only one admission remained. Selected output

```text
{'sender_auth_failure_confirmed': True, 'one_valid_submission': True, 'grant_withdrawn': True}
after revocation FORBIDDEN
{'no_extra_admissions': True}
{'stopped': True}
{'cpu_usec': 10030081, 'peak_bytes': 188743680, 'oom_kill': 0, 'load': 6.93994140625}
lane complete 22.429 seconds
```

## T3 · Linux checks and teardown

At 23:21:04 the last isolated job ran tests/durable/test_pool.py under
Python 3.14.4. It included the partial thread startup regression.
The asyncio fixture scope deprecation warning remains. Selected output

```text
============================== 23 passed in 0.91s ==============================
{"suite_exit": 0}
{"stopped": true}
{"cpu_usec": 16066149, "peak_bytes": 240566272, "oom_kill": 0, "load": 7.52099609375}
lane complete 34.982 seconds
```

The client waited for each SSH command to exit. All three jobs reported
database shutdown and zero OOM kills. Unit counters were sampled near
exit. The final remote state and local SSH check at 05:21:44 UTC on
December 24 returned

```text
LoadState=not-found
ActiveState=inactive
Result=success
trial ssh processes 0
```

The 25 pinned dependency wheels and application wheel passed archive and
internal RECORD checks. Cross-target pip staging with indexes disabled
succeeded on the Mac. The live KVM used direct extraction on disposable
storage. No Linux venv installation or broader regression is claimed here.
The dependency audit used explicit pins without dependency expansion.

```text
26 wheel records verified and base dependency versions satisfied
No known vulnerabilities found
```

The [Linux kit](../pool-trial.md) targets this KVM platform. No Linux
software or service was left running by the trial. No production
telemetry was collected to quantify contention. The remaining site
work requires aroora online in its approved window, matching builds,
restricted private routing, independent fence proof and a promotion
decision. Neither the single-primary KVM run nor the Mac rehearsal
supplies that evidence. No availability or throughput guarantee follows.
