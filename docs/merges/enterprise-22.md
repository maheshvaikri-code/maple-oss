# PR 33 • Enterprise phases 1–22 into main

Class L · 27 December 2026 · Release Manager

The owner requested pushing and merging all branches. Baseline 655a67f had 22 outstanding local tips. All were ancestors of 50ec8d7, the last Phase 22 commit. No remote-only branch had unique work. A separate integration branch preserves every source tip and the existing local README edits stay outside the PR. Use a fast-forward after all hosted checks pass on the final head. Refuse a changed base or head and verify ancestry again after integration.

## Council

| Member | Decision | Evidence |
|---|---|---|
| Code Reviewer | Approve | [Code review](../reviews/enterprise-22-merge-code.md) |
| Security Reviewer | Sign off | [Security](../qa/enterprise-22-merge-security.md) |
| QA Engineer | Pass | [QA](../qa/enterprise-22-merge.md) |
| Project Reviewer | Sign off | [Scope](../reviews/enterprise-22-merge-scope.md) |
| Compliance Officer | Sign off | [Compliance](../qa/enterprise-22-merge-compliance.md) |

## Integration changes

The owner approved “Yes, verify Windows refusal and retain full POSIX coverage” on 27 December. Non-POSIX storage and resident startup now fail before ownership checks or pipe setup. Platform-specific tests check refusal and absence of side effects. All CI jobs remain enabled. Five plans now use a portable checkout reference. The prior workstation path remains in earlier commits. No history rewrite.

## Decision

Source integration only. No release, deployment, production workload, new remote trial or claim of complete physical resilience. If withdrawal is needed, prepare and review a revert against the baseline, preserving later independent work and retained state.

Unanimous for 0fae8e0. Zero open major findings, blockers, vetoes or waivers. The council records and this verdict add documentation only. Require successful hosted verification including native Windows on the final PR head.

## Hosted follow-up

[Initial matrix results](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52168943676) blocked integration. Python 3.10 rejected SCIM listings without query fields. Linux and macOS reporting tests lacked PostgreSQL tools. Windows exposed unsupported private directory and authority assumptions and a blocked request reader. Applied the following changes without disabling jobs or extending deadlines.

- Pass only supplied fields to the strict query parser.
- Make the PostgreSQL 17 executables and existing durable extra available in the applicable test jobs.
- Verify Windows refusal before approval storage and failover. Exercise candidate receipt mismatch independently of the unsupported controller.
- Limit each body read to the remaining ingress budget. Reproduce an interrupted writer with a reader still waiting.

Ran pytest with the harness drill, private PostgreSQL 17 and local NATS against the 97c3ed8 archive. The seven skips cover driver availability and transport capabilities.

~~~text
6153 passed, 7 skipped, 5 subtests passed in 320.14s (0:05:20)
~~~

All five council members independently approved through 97c3ed8. No open blockers, major findings, vetoes or waivers. The final documentation commit updates these records and the changelog. Require green hosted checks on that exact head.

## CI evidence correction

The [preflight run](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52172080483) passed all 49 resilience cases but could not find the named deadline test because parametrization added suffixes. Commit cf4586a gives each scenario a distinct name and reuses the same assertions. No gate or runtime change. Independent incremental votes on de6e56c..cf4586a were Code PASS, Security PASS, QA PASS, Scope PASS and Compliance PASS under the existing synthetic-data restriction. Zero vetoes or waivers. The local preflight produced

~~~text
49 passed in 1.53s
resilience: 49 distinct passing tests
~~~
