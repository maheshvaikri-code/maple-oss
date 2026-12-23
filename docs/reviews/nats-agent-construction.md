# G4 review · NATS agent construction

Code Reviewer · 2026-12-22 · `fix/nats-agent-construction`

Reviewed the staged diff against the [construction plan](../plans/nats-agent-construction.md).

## Verdict

- [x] Pass. No findings.

The agent checks the same policy flags before allocating the NATS loop and
retains the broker name and control list in the refusal. When the driver is
absent, the factory still returns the dependency error first. The factory
delegates URL selection to the existing broker constructor, which compares
the scheme case-insensitively and keeps the original user info and endpoint.

The driver receives the configured URL. Displayed construction errors,
registry metadata, cluster information and connection diagnostics omit
userinfo. Driver exception text is excluded from connection logs and
callbacks. The exception's broker_url attribute still carries the original
value for callers. The roadmap and changelog distinguish
construction fixes from the remaining security enforcement work.

## Independent checks

`git diff --cached --check` exited 0 with no output. Construction tests ran
without a server. Live delivery remains a separate integration check.

```text
$ python -m pytest -q --no-cov tests/broker/test_nats_agent_construction.py
tests/broker/test_nats_agent_construction.py .......                     [100%]
============================== 7 passed in 0.04s ===============================
```
