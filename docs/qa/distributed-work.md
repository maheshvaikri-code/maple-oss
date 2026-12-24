# Distributed MAPLE · private qualification · December 24, 2026

**Candidate e40f6ea passed the combined three-host exercise.** The test
covered two independent Agent processes with live registry checks,
PostgreSQL-backed workflow stages, a three-case evaluation campaign and
a one-request mailbox limit. This was synthetic traffic on temporary
infrastructure. Production workloads were outside the test.

[Secure routing](secure-routing.md) · [G4 review](../reviews/distributed-work.md)
· [G5 QA](distributed-work-independent.md) · [Security](distributed-work-security.md)
· [Installation and limits](../releases/distributed-work.md)

## Work history · Central time

| Time | Build and result |
| --- | --- |
| 14:53 | fb6bc5d reached preflight but failed strict TLS. Corrected the test issuer. The separate routing regression suite, collected before the fixture change, reported 3,173 passed, seven skipped and five subtests passed. |
| 14:54 | ac97c91 ran the isolated [routing exercise](secure-routing.md) with real Agents. Both directions worked and retirement blocked sends. |
| 14:58 | a19396c passed the first combined run in 31.387 seconds. Both parallel actions were held on different Linux hosts. |
| 14:59 | Review reproduced a reversed-order join under a stale worker configuration. The new regression returned `Failed: DID NOT RAISE DurableError`. |
| 15:00 | Added a grant-scoped definition check before worker registration. The stale plan was refused. The graph, quota, evaluation and live Agent tests reported 39 passed. |
| 15:05–15:06 | Rebuilt from e40f6ea. Ran fresh preflight, live traffic, deny cases and teardown. Both controller and remote jobs exited successfully. |
| 15:07 | Verified both offline package manifests. A clean Mac install passed the integrated checks. The first local Linux dependency-resolution attempt requested a missing 3.14 interpreter. Cross-platform resolution succeeded using a target version with the existing 3.12 interpreter. |

## Environment and evidence

The Mac arm64 observer ran Python 3.12 and NATS 2.10.29 over private
loopback tunnels. Both Linux x86_64 participants ran Python 3.14 with
PostgreSQL 18.7 tools. The three preflight reports matched the wheel and
recorded three different host hashes. The controller retained synthetic
receipts and evaluation counts. The KVM role label in preflight is
standby. This run used the KVM as a worker. Only aroora hosted a database.

The observer required simultaneous active leases before releasing either
branch. It released b before long_branch and required the join to wait,
return declared order and record the correct principal for each action.
It resubmitted the original key and checked unchanged history. Evaluation
collection was refused before the third case. Rescheduling preserved the
run IDs. One intentionally failing evaluator tested the negative outcome.
The observer reopened the ledger and required replay to count zero cases.
The mail exchange retried the original key at capacity, refused a second
key, accepted the first reply, then admitted the second key. No production
message or external side effect was used.

Selected combined-run output in sequence

```text
primary maple-three-trl24.scope postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
standby maple-trial-qhwmdbup.service postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
preflight_passed 2.3.0.dev0+ge40f6ea
{'started': 'alpha'}
{'started': 'beta'}
{'peers': ['beta']}
{'peers': ['alpha']}
{'sent': False}
{'sent': True}
{'received': 'alpha'}
{'sent': True}
{'received': 'beta'}
{'seeded': True}
{'holding': 'long_branch'}
{'holding': 'b'}
both branches leased across hosts
{'completed': 'b'}
{'completed': 'long_branch'}
{'joined': True}
join in declared order [4, 5] after reversed completion, receipt replay verified
{'evaluated': 'alpha'}
{'evaluated': 'beta'}
{'evaluated': 'alpha'}
intentional negative case counted, zero duplicates {'total': 3, 'passed': 2, 'failed': 1}
{'duplicate_preserved': True, 'full': True}
{'replied': True}
{'capacity_restored': True}
{'retired': 'beta'}
{'peers': []}
{'sent': False}
{'sent': False}
Could not withdraw secure registration, awaiting expiry
returning true from eof_received() has no effect when using ssl
{'drained': 'beta'}
{'clean': True, 'cpu_usec': 8674532, 'peak': 127623168, 'oom': 0, 'load': 6.93310546875}
returning true from eof_received() has no effect when using ssl
{'drained': 'alpha'}
{'no_active_registrations': True}
{'stopped': True}
{'clean': True, 'cpu_usec': 2210300, 'peak': 185778176, 'oom': 0, 'load': 0.73193359375}
broker stopped and temporary credentials removed
trial complete 34.284
```

The first refused send used an unlisted link. The final pair followed
a committed grant removal and registration expiry. The retired session
could no longer withdraw its own record. The subsequent database count
confirmed no live registrations. The EOF notices came from the TLS
transport on shutdown. These tests establish admission behavior, not
recall of work already admitted.

Both jobs used the [site limits](../plans/three-host-pools.md). Cloud
KVM peak memory was 127,623,168 bytes. Aroora peak memory was 185,778,176
bytes. Both recorded zero OOM events. The KVM ran one job at a time.
After the final run, the KVM one-minute load was 6.94. Aroora stayed on.
Readback from the two named units and local SSH count follows.

```text
LoadState=not-found
ActiveState=inactive
LoadState=not-found
ActiveState=inactive
trial ssh processes 0
```

## Candidate quality checks

The Mac installation used only the packaged wheels and private test
services. The tests covered the secure adapter, live Agent pair, strict
TLS and rotation, route SQL, graph, quotas and evaluation. These cases
overlap the repository suite. The Linux wheelhouse resolved offline to
24 packages. The host trials loaded the verified Linux wheel files from
private scratch directories. There was no system-wide installation.

```text
No broken requirements found.
82 passed in 1.20s
15 files would be left unchanged.
0
Success: no issues found in 15 source files
Success: no issues found in 139 source files
```

Black, isort, Flake8 and mypy covered the changed Python files. Package
typing covered the 139 source files. The integrated development environment
ran pip-audit with the editable checkout excluded. No known vulnerabilities
were reported for that environment. This does not audit native server
binaries or certify the Linux environment.

## Final regression and rate sample

The checkout at e40f6ea ran locally with PostgreSQL 17.12, NATS and
the harness drill enabled. The suite finished at approximately 15:11.
Two skips require an absent NATS driver, three require protobuf and
two cover policy enforcement on transports that do not claim it.
Separate runs of broker configuration without the driver and serialization
with protobuf produced the second and third lines. These overlap the suite.

```text
3212 passed, 7 skipped, 5 subtests passed in 330.01s (0:05:30)
22 passed, 1 warning in 0.40s
29 passed in 0.06s
```

The installed Mac wheel completed a separate two-minute local sample
at 25 scheduled submissions per second with eight workers and 50 ms
steps. All 3,000 calls succeeded with zero missed slots in 120.221 s
including drain. Receipt p99 was 6.440 ms and ready-to-start p99 was
47.047 ms. The [ledger audit](durable-load-audit.md) used IDs 0–2999
and ranks 1500, 2850 and 2970. Its read-only output follows.

```text
integrity_check
ok
rows|keys|runs|bad_ids|bad_times|receipts_under_target|starts_under_target
3000|3000|3000|0|0|3000|3000
rank|ms
1500|3.7966250092722476
2850|5.1058749959338456
2970|6.4399999973829836
rank|ms
1500|11.524
2850|39.194
2970|47.047
```

The sample measures local admission and execution. Cross-host sustained
throughput and the deferred 24-hour qualification remain unmeasured here.
