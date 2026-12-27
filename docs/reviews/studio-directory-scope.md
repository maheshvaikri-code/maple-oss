# Phase 14 • G6 entry review

**Signed for local qualification with disposable synthetic identities on one trusted POSIX host.** Project Reviewer, 2026-12-26. I compared `632d849..baeae8a` with the [brief](../briefs/studio-directory.md), [plan](../plans/studio-directory.md) and [ADR 232](../adr/232-studio-directory.md). Only documentation and screenshots changed after runtime candidate `ff8307e`. This audit uses recorded runs. I did not rerun tests.

| Brief | Evidence for acceptance |
| --- | --- |
| 1. Durable, scoped administration | [Independent QA](../qa/studio-directory-independent.md) created an organization, user, role, assignment and team in Chrome. A separate interpreter recovered an assignment. Tests covered tenant mismatch, workspace uniqueness and stale writes. [Qualification](../qa/studio-directory.md) exercised separate administrator, operator and provisioning processes. |
| 2. Administrator authority and revocation | Independent QA recorded denied policy actions on the administrator endpoint, visible history and rejection of the next operator request after revocation or suspension and reactivation. Qualification recorded eight denied concurrent readers after revocation committed. Already dispatched operations can finish. |
| 3. Isolated SCIM subset | The [guide](../studio-directory.md) documents Users and Groups, supported operations and exclusions. Independent QA checked cross-organization denial, membership changes, bearer rejection and retirement. The TLS probe confirmed provisioning granted no access. A trusted provisioner can reactivate an existing assignment. |
| 4. Compatibility and interface | [Qualification](../qa/studio-directory.md) records development, local MFA and OIDC flows, PostgreSQL operators, three MFA profiles, keyboard use, themes, zoom and reflow. Independent QA checked token redaction. Keyboard coverage was limited and does not certify accessibility. |

The diff covers plan A–D including the lab, browser checks and CI wiring. I found no unrelated scope, SDK change, PostgreSQL migration or deployment. [G4](studio-directory.md) closed the blank-query MAJOR with regression coverage at `ff8307e`. [Security](../qa/studio-directory-security.md) confirmed the terminal safeguard and signed that candidate. The guide requested by independent QA landed in `fa08f2d`. No open blocker, major finding or waiver identified.

[QA](../qa/studio-directory.md) records local formatting, lint, typing and the clean-archive suite. Seven skips concern NATS capabilities and optional protobuf. Recorded summary follows.

~~~text
5803 passed, 7 skipped, 5 subtests passed in 302.43s (0:05:02)
~~~

The README, Unreleased changelog, guide and [rollback checklist](../releases/studio-directory.md) accompany the gate records. The tree was clean before this report and `git diff --check 632d849..baeae8a` produced no output. Final filing and G7 remain with the coordinator. [Privacy](../qa/studio-directory-privacy.md) blocks real personal data pending approved purposes, retention and tested erasure including backups. This sign-off does not authorize publication, partner integration or deployment.
