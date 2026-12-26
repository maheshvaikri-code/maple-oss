# Phase 5 sequence

1. Add transactional PostgreSQL routines under the existing install lock and deny table access. Reinstall on a populated lab. Roll back by stopping admissions and preserving rows for reconciliation. No destructive down migration.
2. Bind typed graphs to the authority. Validate topology and supported stage rules before admission. Use host-registered handlers and current authority at dispatch. Keep effects out of forks.
3. Exercise the [acceptance cases](../briefs/distributed-guardrails.md) in tests/durable/test_guarded.py with two identities, deterministic expiry and synthetic effects. Verify stale completions cannot publish. Check the original compiler still rejects guarded objects.
4. Independent review and verification, package checks, operator notes and retrospective. No external release.
