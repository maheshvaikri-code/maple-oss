# Application and recovery qualification · 1 January 2027

The source candidate supports [registered host submissions](../production-runtime.md). Tests used synthetic data on a Mac, disposable PostgreSQL 17.12 databases and Python 3.12. A separate, monitored KVM process executed one bounded batch. No production deployment, customer identity, payment or public endpoint was used.

## Application evidence

| Path | Observation | Remaining boundary |
| --- | --- | --- |
| Bot → Workspace → answer | Cited retrieval, scope refusal, independent review, reopening and duplicate delivery. A tabbed citation now reaches the editor. | Hosts provide authentication, storage and document policy. |
| Web Fleet → answer | Verified frames, actor scope, score and independent review before submission. | External accounts and browser actions unchanged. |
| Web Network → answer | A separate reviewer confirmed the referral, revision and release. Stale or replayed confirmation failed. | Private relay only. Live federation remains a separate qualification. |
| Agent Harness → triage | An approved journal result survived reopening and produced a queue in the checkpoint. | The route accepts a completed result. It does not grant sandbox commands. |
| Mailbox and A2A → triage | Native and adapted copies converged on one receipt. A conflicting envelope and an unauthorized domain were rejected. | Authentication of the transport remains a host duty. No external partner traffic. |
| Model dispatch | An approved synthetic policy was sent to local Qwen through the CLI worker. A separate HTTP fixture covered redirect refusal, blank inputs and oversize inputs. | One live question demonstrates integration only. Site-specific evals, quotas and provider availability still matter. |

### Live provider

The private worker used the existing loopback endpoint, one synthetic document and temporary identities. The expected answer came from that document. Two deliveries straddled a release pause. Observe contained a single agent event. The worker and private cluster were stopped. From a configured checkout with the Bot source on PYTHONPATH, run only with a local model explicitly authorized.

~~~sh
PYTHONPATH="$PWD:$PWD/apps/maple-bot/src" python -m tests.production_qwen_trial
~~~

~~~text
qwen3-8b approved=1 deliveries=2 unique=1 answer=30 agent_events=1 elapsed_s=1.010
~~~

## Recovery under duplicate load

Six concurrent clients shared one dedicated submitter role. The harness delivered 64 distinct synthetic invoices twice, paused the active version and processed the first 96 graph steps. It stopped the source and verified every file in a cold copy before starting a new PostgreSQL data directory. It compared status, revision and history, rejected a new submission and changed replay, redelivered all originals twice, then drained the queued work. It compared all checkpoints against expected outputs and an independent in-memory effect list. The measured interval includes verification, restored startup, reconciliation and drain. Backup creation is excluded. This is a clean-stop test, without a claim of exactly-once remote effects or a production recovery objective.

~~~sh
MAPLE_GRAPH_RESTORE=1 python -m pytest -o addopts= -qs tests/test_production_recovery.py
~~~

~~~text
clients=6 requests=256 unique=64 before=32 after=32 duplicate_effects=0 admission_s=0.172 restore_reconcile_drain_s=1.601
~~~

The light soak used benchmarks.durable_soak with 120 samples, one per second in a dedicated socket-only cluster. Median receipt latency was 5.084 ms, nearest-rank p95 was 18.086 ms and maximum was 26.075 ms. These are observations at light load. The full-rate 24-hour soak remains deferred by request.

~~~text
{"event": "complete", "workspace": "soak_c1a3edefa1a1494fb61c7eaf55c5d4d2", "profile": "light", "verified": 120, "elapsed_seconds": 120.013}
~~~

## Separate worker lane

After a Mac rehearsal, one monitored dynamic-user KVM unit ran the same pure classify function from the triage handlers over a pinned SSH pipe. The Mac retained the disposable database, validator, worker registration and role credentials. The KVM received six synthetic category inputs. The remote process checked non-root execution, half a CPU, 128 MiB memory, zero swap and 16 tasks before accepting work. The unit had a 45-second limit, nice 19, private networking and strict filesystem protection. The Mac compared each answer, each persisted queue and each repeated submission. No database promotion or public listener. The unit exited and the final capacity check passed. This consumed the monitoring window.

~~~text
kvm 6/6 classified, 12 guarded steps, 6/6 original receipts after pause, exit 0
5.64 5.73 5.46
MemAvailable:   39979944 kB
capacity-ok
~~~

Aroora did not complete SSH banner exchange, so no job ran there. Keep the simultaneous three-host trial open. Prior cross-host evidence is separate from this candidate.

## Regression record

Clear default pytest exclusions with -o addopts= and use only an isolated cluster with MAPLE_TEST_POSTGRES=1, PostgreSQL tools on PATH and a Python environment containing pg8000 even in child processes. The initial test environment made that driver available through PYTHONPATH only. Isolated subprocesses failed before handoff and evidence capture. Running with a self-contained interpreter fixed the setup without weakening any test.

The following excerpts are in order. The durability suite includes enterprise load, restore, qualification, Connect qualification, paired recovery and Studio recovery. Its two opt-in graph drills ran separately with MAPLE_GRAPH_RESTORE=1. The dedicated recovery group used MAPLE_TEST_HARNESS_DRILL=1 and the site preflight tests. The applications group includes Agent Harness, Mailbox, adapters, Connect, Workspace, Studio Fleet and Bot. The combined group includes production, management Studio, workflow, identity, Designer and registered runtime. The security group covers credentials, vault and supply-chain checks. Some groups overlap.

~~~text
795 passed, 2 skipped in 97.36s (0:01:37)
2 passed in 2.50s
75 passed in 13.20s
1963 passed in 52.35s
225 passed in 22.76s
194 passed in 1.33s
~~~

The fresh pip-audit run used the 72-version qualification inventory. The web audit checked the Web dependency tree. Bandit reported no findings for the three new host modules. Refresh both dependency inventories against the exact deployment build.

~~~text
No known vulnerabilities found
Python audit covered 72 packages.
Web audit passed.
Success: no issues found in 8 source files
~~~

[Independent QA](production-qualification-independent.md) · [Code review](../reviews/production-qualification.md) · [Security review](production-qualification-security.md) · [Release checklist](../releases/production-qualification.md)
