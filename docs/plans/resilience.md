# Phase 6 work packages

Frozen contracts from d3db7d2, [acceptance criteria](../briefs/resilience.md).

- Breaker worker owns maple/error/circuit_breaker.py and tests/error/test_breaker_resilience.py. Criterion 2. Preserve should_allow, record_* and status interfaces used elsewhere.
- Executor worker owns maple/task_management/fault_tolerance.py and tests/task_management/test_executor_resilience.py. Criterion 3. One bounded delayed queue per executor, interruptible waits, reject overload visibly, preserve use before explicit start if currently supported. No public signature changes.
- Retry worker owns maple/error/recovery.py and tests/error/test_retry_resilience.py. Criterion 4. Preserve None as caller authorization for ordinary errors and uncapped helper default. Refuse retryable=False, COMMIT_UNCONFIRMED and explicit unknown outcome errors. Avoid logging arbitrary error details. No public signature changes.
- Integration owns RunServer and enterprise TLS, listener tests, CI and qualification. Verify timeouts and capacity with loopback, check lifecycle and document limits and rollback. Review shared behavior before promotion.
