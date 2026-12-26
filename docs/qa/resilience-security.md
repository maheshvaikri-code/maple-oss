# G5 security review · Core runtime resilience

[ROLE: Security Reviewer] · [Brief](../briefs/resilience.md) · d3db7d2..fa70839

**Security sign-off for local engineering.** No blocking security finding. Release qualification still requires fresh dependency data. This review covers local listeners and scheduling, with no external service or deployment checks.

## Boundary decisions

- Unauthenticated peers can consume workers. The listener reserves one of 32 slots before starting a thread or negotiating TLS. A duplicated socket lets shutdown and the ingress deadline interrupt a blocked handshake or body read. The duplicate is closed on thread startup failure and worker exit. A disconnected caller cannot infer whether an admitted operation completed.
- Local authorization and enterprise certificate, bearer and policy checks remain in place. Enterprise POST rechecks credentials after reading input. No new shell, dynamic execution, SQL, path construction, unsafe deserialization or relaxed TLS verification. CI uses a quoted temporary report path.
- Delayed retries share a bounded queue. A task already pending cannot acquire a second slot. This does not bound historical records or forcibly stop a running callback. Callback errors use fixed messages. Breaker generations isolate late results. The explicit retry helper rejects known uncertain outcomes and retry prohibitions before sleeping or reissuing work. Callers remain responsible for idempotence.

## Evidence

At fa70839 the partial-body test omits the event stream, so the request enters the rejection drain. Add an authenticated case for accepted input. Independently exercised the accepted path on loopback with a mock stream, a generated bearer, an observed entry into _read_body_bytes, a 250 ms deadline and partial writes 60 ms apart. Verified disconnect, worker exit and no publication.

Used /tmp/maple-durable-1223/env/bin/python with PYTHONPATH set to the working tree. The listener test request literal was split across lines during review. Pytest warned that the asyncio default fixture loop scope is unset.

```text
accepted body read entered, disconnected, worker idle, publish calls 0
$ python -m pytest -o addopts= -q tests/autonomy/test_listener_resilience.py tests/error/test_{breaker,retry}_resilience.py tests/task_management/test_executor_resilience.py tests/autonomy/test_enterprise_server.py tests/test_request_contracts.py
70 passed in 3.42s
$ python tools/check_secrets.py --base "$(git rev-parse d3db7d2)"
Secret scan clean across 6 commit(s).
```

Applied the same credential patterns to tracked and nonignored untracked working files. Dependency declarations are unchanged. Ran pip-audit in process with DNS and connections denied and cached advisory responses read without freshness checks. This covers installed third-party packages only. New advisories may be missing.

```text
working tree matches 0
$ python -m pip check
No broken requirements found.
$ pip-audit --local --skip-editable --progress-spinner off --cache-dir ~/Library/Caches/pip-audit
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Recheck through 2f54f17

**G5 security sign-off confirmed.** Commit 88803c4 closes the accepted-input coverage gap. The authenticated upload reaches the body reader, sets the idle timeout to five seconds and uses a 200 ms ingress limit. The two-second client timeout distinguishes the absolute deadline from idle timeout. The test confirms disconnect, worker release and an empty event stream. The bearer value is a local test fixture.

Commit 2f54f17 validates retry policy before accounting, avoids unbounded integer powers and reapplies the delay cap after jitter and scaling. No dependency or authorization changes. Same targeted command and warning as above.

```text
$ python tools/check_secrets.py --base "$(git rev-parse d3db7d2)"
Secret scan clean across 8 commit(s).
$ python -m pytest -o addopts= -q tests/autonomy/test_listener_resilience.py tests/error/test_{breaker,retry}_resilience.py tests/task_management/test_executor_resilience.py tests/autonomy/test_enterprise_server.py tests/test_request_contracts.py
72 passed in 3.57s
```

## Clock recheck at f2e511d

**G5 security sign-off confirmed.** Listener deadline creation, admission and interruption use the same perf_counter clock. Retry scheduling, polling and the cap assertion use it consistently too. No authorization, dependency or retry-budget changes. Same asyncio warning as above.

```text
$ python tools/check_secrets.py --base "$(git rev-parse d3db7d2)"
Secret scan clean across 11 commit(s).
$ python -m pytest -o addopts= -q tests/test_clock_discipline.py tests/autonomy/test_listener_resilience.py tests/error/test_{breaker,retry}_resilience.py tests/task_management/test_executor_resilience.py
70 passed in 1.42s
```
