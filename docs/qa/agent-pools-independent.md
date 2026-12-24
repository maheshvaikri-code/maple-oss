# Independent pool QA · 2026-12-23

**G5 QA verdict for P1–P3** — Pass at `158820b`. The original range
`7e64483..1861e8a` required a P1 correction. P4, release qualification,
the broader regression suite and security review are separate checks.

| Brief | Executed check | Result |
|---|---|---|
| P1 | Reject malformed prefix, stop, delay and size. Interrupt registration and fail the second thread launch. Check withdrawal and zero early polls. | Passed after the startup fix |
| P2 | Resume after idle, interrupt a sibling with COMMIT_UNCONFIRMED, assert a single invocation per slot and drain before withdrawal. | Passed |
| P3 | Hold four leases across two spawned processes. Check distinct principals, PIDs and registrations. Stop both pools, verify empty discovery and unchanged queued status, then complete the fifth job on a replacement. | Passed on disposable PostgreSQL |

## Startup regression

The first local run included the incoming regression test against the
original implementation. Starting the second thread raised an error while
the first thread had already polled. This violated P1.

```text
tests/durable/test_pool.py:153: in test_failed_thread_start_never_claims
    assert not polled.is_set()
E   assert not True
1 failed, 23 passed in 0.74s
```

Commit `158820b` gates polling on successful submission of all slots.
I ran the corrected suite twice with fresh local PostgreSQL clusters
(Unix sockets only) and loopback NATS on port 24644. Both servers were
stopped after each run. The environment emitted a pytest-asyncio warning
about the unset default fixture loop scope.

```text
$ python -m pytest tests/durable/test_pool*.py -p no:cacheprovider -q -o addopts= -rs --tb=short
........................                                                 [100%]
24 passed in 0.95s
```

```text
........................                                                 [100%]
24 passed in 1.00s
```

## Additional boundary probe

With a 125-character prefix and a simulated worker, each polling thread
checked the complete registered set and joined a barrier before requesting
stop. The probe checked for an empty set after each invocation. Columns
give pool size, idle seconds and outcome. This checks thread coordination
without making a database throughput claim.

```text
1 0.05 drained
2 0.051 drained
31 59.999 drained
32 60 drained
33 1 rejected
0 1 rejected
1 60.001 rejected
1 0.049 rejected
```
