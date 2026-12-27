# Phase 13 • G6 entry review

**Signed for local engineering handoff only.** Project Reviewer, 2026-12-26. Reviewed `8b31e32..6260ff0` against the [brief](../briefs/studio-identity.md), [plan](../plans/studio-identity.md) and [ADR 231](../adr/231-studio-identity.md). The diff after runtime candidate `1b5499e` contains only documentation and screenshots. This audit uses recorded verification without rerunning tests.

| Brief | Evidence for acceptance |
| --- | --- |
| 1. Login choices and mandatory factors | [Independent QA](../qa/studio-identity-independent.md) exercised both browser suites and rejected missing factors and invalid signed claims. The HTTP suite checks the absence of a development token. [G4](studio-identity.md) confirmed exclusive server mode selection. |
| 2. Operator and approval authority | Independent QA rejected mismatched bindings and both forbidden role actions. Separate author and reviewer sessions completed a PostgreSQL approval with policy v2. |
| 3. Guessing, replay, revocation and expiry | Independent QA recorded concurrent reuse checks, HTTP 429 on attempt six, replacement and logout, and exact 900 and 28,800 second boundaries. Chrome cleared an open dialog on injected denial. The server clock and browser denial checks were separate. |
| 4. Offline qualification | [QA](../qa/studio-identity.md) used synthetic accounts, Chrome, PostgreSQL and a loopback HTTPS issuer with PKCE and signed tokens. The fixture asserts MFA. No live challenge was tested. |

The diff covers plan A–D and supporting evidence. The durable CI lock pins PyJWT already declared in the baseline security extra. No new SDK, schema, account service or external rollout appears in the diff. [Security](../qa/studio-identity-security.md) and [privacy](../qa/studio-identity-privacy.md) support the local scope. G4 closed its sole minor finding in `1b5499e`. No unresolved blocker, major finding or waiver identified.

[QA](../qa/studio-identity.md) records formatting, lint, typing and clean-archive results, including the reasons for seven skips. Recorded full-suite summary follows.

~~~text
5783 passed, 7 skipped, 5 subtests passed in 311.61s (0:05:11)
~~~

The README, [operator guide](../studio-identity.md), Unreleased changelog and [rollback checklist](../releases/studio-identity.md) accompany the implementation. The tree was clean before this report. Final filing and G7 remain with the coordinator. Site use, publication and production approval are outside this sign-off.
