# Secure Agent routing review at 8b868e2

[ROLE: Code Reviewer] · G4 · 2026-12-24

Reviewed changes since ccfc5c3 against the [brief](../briefs/secure-routing.md), [plan](../plans/secure-routing.md) and ADR 185. Excluded the unrelated README title edit.

## Verdict

Pass to G5. No blocker or major findings in the reviewed changes.

- Only the explicitly injected secure broker binds the config. Default transport selection and Agent signatures are unchanged. Optional database and NATS drivers remain lazy.
- The subscription precedes registration. SQL checks both named principals, grants, capability and expiry in one workspace and fences the local incarnation. Send repeats the check after discovery. Inbound admission independently checks the sender after wire validation.
- Shutdown closes admission, cancels receive and renewal tasks, then attempts withdrawal with the local token. A failed withdrawal can leave presence visible until lease expiry. A verified route does not guarantee delivery or authenticate the specific peer process within a shared login. Keep the isolated trust domain and session eviction requirements of ADR 185.
- Reviewed the live test cases for grant loss, registration replacement and certificate rotation. Live execution belongs to G5. Release documentation and changelog remain outside this code snapshot.

## Local evidence

```text
$ .venv/bin/python -m pytest -q tests/broker/test_secure_agent.py | tail -12
============================== 11 passed in 3.37s ==============================
```

Additional in-memory concurrency probe with the offline fixture and two executor threads. Held the peer lookup on an event, started Agent.stop(), waited for the broker's closed flag, then released the lookup. Observed output follows.

```text
Error sending message: {'errorType': 'SEND_ERROR', 'message': 'Secure route unavailable', 'details': {'messageType': 'PING', 'receiver': 'beta'}}
send refused True undrained 0 publish count 0 thread alive False
```
