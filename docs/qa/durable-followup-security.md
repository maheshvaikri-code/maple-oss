# G5 security review · durable reliability follow-up

**Pass for local synthetic testing** · Security Reviewer · 2026-12-23 · baseline `ee2c3c3`

No blocking security findings in the seven Python files reviewed against the [durable brief](../briefs/durable-runtime.md). The initial application review was static. The startup recheck below adds offline tests. I did not access running labs, run the drills or contact external services.

## Boundaries reviewed

- The broker now closes a reconnecting client and clears live subscriptions and handler maps after close. Pending agent subscriptions persist for the next client. Explicit unsubscribe removes the pending entry. Reuse assumes the same trusted identity and broker configuration. Disconnect alone does not revoke a pending subscription.
- The restart drill uses synthetic messages, a fixed executable with separate arguments, loopback binding, bounded polling and an outer timeout. It assumes a trusted local host and PATH. The added restart does not introduce a remote endpoint or transmit credentials.
- The load audit uses fixed aggregate SQL and bound values. It rejects retried tasks and invalid start delays and reports a fixed latency error code. The added test writes target generated workspaces or fixture task IDs with bound parameters. Local ticket data stays in the test's temporary directory.
- The registration tests check denied renewal and completion after revocation, expiry and withdrawal, including reuse of an agent ID. They compare state and history across refused writes. The approval recovery tests check that replay leaves an uncertain action paused and that only one service call occurred. No production grant or authentication logic changed.

## Evidence

A local pattern scan of changed and untracked files and outgoing patches checked private key headers, common service tokens, credential URLs and quoted secret assignments. Custom credentials may evade this check.

```text
files 7 credential candidates 0
commits 0 credential candidates 0
```

No dependency declaration or lock changes. I ran pip-audit with `--disable-pip --no-deps --strict` on the 23 durable CI pins plus installed `nats-py==2.17.0`. The offline wrapper blocked DNS and connections and read cached responses without freshness checks. Results exclude newer advisories and native binaries. The audit client warned about LibreSSL and recommended hashed pins. Final output and exit status follow.

```text
No known vulnerabilities found
0
```

## Startup replay recheck

**Pass for the same scope.** Reviewed the revised broker and its injected-client tests. The startup guard keeps agent sends queued until subscription replay completes. Send authorization and the queue limit still apply. A concurrent connect during replay returns an error. Missing subscriptions abort startup. Both cancellation and replay failure close the client before the next connection. This assumes callers serialize shutdown and restart and keep the same identity. The tests exercise queued agent messages, with no live service.

Credential pattern recheck, followed by the isolated test result (pytest-asyncio also warned about the unset fixture loop scope).

```text
maple/broker/nats_broker.py:0
tests/broker/test_nats_recovery.py:0
$ .venv/bin/python -m pytest -q tests/broker/test_nats_recovery.py -o addopts=''
......                                                                   [100%]
6 passed in 0.05s
```
