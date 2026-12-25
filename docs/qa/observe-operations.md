# Observe operations · 25 December 2026

[Brief](../briefs/observe-operations.md) · [Decision](../adr/198-observe-operations.md) · [Runbook](../../apps/maple-web/OPERATIONS.md) · [Review](../reviews/observe-operations.md)

## Work history

3945606 froze the contracts. 2fe3247 added a streaming sender and SnapLLM measurement. b7177a1 added a tenant-bound incident store. e945e78 joined the modules behind scoped roles. Local two-process rehearsal preceded remote work. Independent review found four issues. The added tests reproduced all four before e823635 corrected them. Only one KVM job was authorized. The sender is unchanged since the trial. The revised collector, incident logic and Qwen adapter were requalified locally only.

## Three-host evidence at e945e78

The operator confirmed production monitoring for a single bounded synthetic telemetry job. Used pinned SSH identities, exact hosts, synchronized Linux clocks and the [site limits](../plans/pool-site.md). Admission load was 4.68 and available memory 41567876 KiB. No competing MAPLE job. The Mac ran two disposable private controllers sharing a fresh local ledger. The Linux roles in the preflight are names for distinct hosts. No PostgreSQL writer or standby was provisioned on Linux and no host or database was promoted.

The previously qualified offline Core wheel was reused after verifying no source changes under maple, project metadata or preflight since 6cd2698. Verified the complete staged bundle and individual entries, and separately pinned the new sender. Each host executed the sender in an isolated temporary root with a distinct signing key and producer grant. Commands and receipts used private SSH channels and loopback forwards. No private keys or bearer tokens were included in the bundle.

| Artifact | SHA-256 |
|---|---|
| Core 2.3.0.dev0+g6cd2698 | ddc9613b4d1a3f1e29a0f9e7480772527693e803eebffb48426b56afd937701e |
| Linux lab kit | 88fa4a58aa936018a14e22b158780489f014b4fbe043c21a035982a27137d110 |
| ops_sender.py | 3409aee4149ed925d1c6fca4f648907853c2406c62909abb077b15a02ccd7db7 |

Aroora used a delegated user scope, 100% CPU, 768 MiB memory, zero swap, 64 tasks and external timeout. The KVM ran one dynamic-user low-priority service with 50% CPU, 512 MiB memory, zero swap, 48 tasks, 256 MiB temporary scratch, loopback-only network and 220 seconds plus eight seconds shutdown. Verified effective control values before executing work. The controller imposed a 160-second exercise deadline.

Each remote producer submitted one distinct event. The Mac terminated only its first disposable collector. The resulting failed connections below were expected. Each producer submitted its identical first batch and a new event to the surviving process through sender fallback. Verified all four producer/event pairs in the ledger. Both remote temporary roots were removed. The units returned inactive, KVM load was 4.27 and available memory 41595060 KiB. No production service was targeted. Aroora remained on.

```text
primary maple-web-ops63f78f99.scope postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
standby maple-web-ops63f78f99.service postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
preflight_passed 2.3.0.dev0+g6cd2698
{'added': 1}
{'added': 1}
connect_to 127.0.0.1 port 55285: failed.
connect_to 127.0.0.1 port 55285: failed.
{'replay': 0, 'new': 1}
{'clean': True, 'cpu_usec': 680982, 'peak': 114044928, 'oom': 0, 'load': 1.2041015625}
connect_to 127.0.0.1 port 55285: failed.
connect_to 127.0.0.1 port 55285: failed.
{'replay': 0, 'new': 1}
{'clean': True, 'cpu_usec': 4098223, 'peak': 107245568, 'oom': 0, 'load': 4.4990234375}
trial complete 4 events 12.768
```

## Local qualification at e823635

Ran an isolated Git archive using locked offline npm installation, npm test, Python unittest discovery with MAPLE_TEST_WEB_PG=1, eight browser suites and pytest on tests/observe. PostgreSQL listened only on an owner-only private socket and stopped afterward. Node 24.24.0, Python 3.12.16 and PostgreSQL 17.12. The pytest asyncio plugin warned about an unset future loop-scope default. Black, Flake8, mypy and Bandit covered the operations files. The npm audit was offline only.

```text
ℹ tests 65
ℹ suites 0
ℹ pass 65
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 348.322958
.......................................................................
----------------------------------------------------------------------
Ran 71 tests in 0.871s

OK
Chrome passed local model, abstention, cancellation, worker CSP and no network calls beyond local assets.
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
Outbox Chrome passed: validation, isolation, replay, concurrent tabs, capacity, tamper rejection
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
MV3 passed: toolbar grant, keyboard read, unchanged demo, reset, invalid data, safe text, exact URL, no requests
Chrome actions passed: trusted confirmation, stale and changed data, navigation, expiry, document replacement, gateway guard, denied, verified, ambiguous result, no resubmission.
Observe passed: Core trace correlation, no-match, cancellation, timeout, failure, clear during run, reload, summary, WASM, review, keyboard, 320px and local-only requests.
Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.
Processed
Processed
Chrome passed local agents, offline replay after lost acknowledgement, scoped sessions, both Core workflows and page-close recovery.
============================= 104 passed in 5.83s ==============================
waiting for server to shut down.... done
server stopped
8 files would be left unchanged.
Success: no issues found in 4 source files
found 0 vulnerabilities
```

## Live Qwen measurement

The operator's local SnapLLM accepted a fixed synthetic prompt with stream disabled. No server configuration changes. The command persisted content-free metadata. Sending the same event to each final collector produced one addition and one replay. Both dashboards displayed the model. No rate was supplied. A responder rescan opened zero additional items and returned one open billing record.

```text
{"prompt_tokens": 44, "completion_tokens": 5, "cost_nusd": null}
{"added": 1, "receipt": "f51c2494233b204a63b3dce9449b8fb38c5a31868a43c453dbb5410f302ca999"}
{"added": 0, "receipt": "f51c2494233b204a63b3dce9449b8fb38c5a31868a43c453dbb5410f302ca999"}
verified 4177 model · qwen3-8b · alerts (3)
verified 4178 model · qwen3-8b · alerts (3)
{"opened": 0}
1 pricing_missing billing open
```

Scope excludes sustained load, independent controller storage failure, external identity federation, public ingress, external incident delivery and production promotion. The pooled lab did not exercise a 24-hour soak. Roll back by stopping collectors and retaining private state under operator policy.
