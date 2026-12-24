# Pool trial · Class L

Test frozen f29a873 without changing application code. No local Linux
access, persistent installations, production changes or full-rate soak.

- T1. Prove a queued receipt survives local synchronous replication and
  a controlled lab promotion. Reject incomplete evidence and dispatch
  only after checking the new writer. Verify result, replay and drain.
- T2. Exercise one persistent Linux pool slot from the Mac under the
  existing KVM safety limits. Verify two batches across registration
  expiry, refusal of wrong credentials, drain and replacement.
- T3. Record host boundaries, failures, measured results and teardown.
  Preserve the independent fencing gate for future three-host testing.
