# Studio identity hardening • G6 entry

**Signed by Project Reviewer on 2026-12-26 for local synthetic use only.** Reviewed `feee221..e6c8670`. Only evidence and release documents changed after the tested candidate `c322963`. This audit uses recorded results. No tests were rerun for G6.

## Acceptance evidence

| [Brief](../briefs/studio-hardening.md) | Evidence and limits |
| --- | --- |
| 1. Shared state | [Independent QA](../qa/studio-hardening-independent.md) observed one successful competing edit, cross-process revocation and outage denial. [Final QA](../qa/studio-hardening.md) recorded all eight readers denied after revocation. An in-flight request can finish. |
| 2. Retention and recovery | The [operator guide](../studio-hardening.md) covers pruning, fencing and restoration. QA checked session expiry at the cutoff, alias removal from the next backup, refusal of stale restores and loss of restored access. Other copies require separate disposal. |
| 3. Named actors and integrity | The approval test asserts the deciding profile. QA verified modified image rejection and detection of a previously valid shorter history against a retained checkpoint. [Security review](../qa/studio-hardening-security.md) requires an independently held latest witness for freshness. |
| 4. Identity integration | The shared Chrome walk exercised managed OIDC with a local issuer. SCIM tests cover authenticated read-only discovery. The CLI probe confirmed provisioning alone granted no access. |
| 5. Two administrators | Approval tests cover grants and existing role changes, self-approval denial, concurrent decisions, rejection, replay, expiry and stale requests. The browser walk exercised two MFA profiles. Independent human custody remains an operational requirement. |

## Scope and handoff

The [plan](../plans/studio-hardening.md) and [ADR 233](../adr/233-studio-hardening.md) match the shared directory, discovery, approval inbox and integration work. The lab, tests and CI exercise those features. No SDK, dependency, existing directory migration or hosted rollout entered the diff. The README and Unreleased changelog link the guide. All three major [G4 findings](studio-hardening.md) closed with rechecks. No waiver was needed.

Final QA records formatting, lint, typing, application and repository checks. The repository summary was `5815 passed, 7 skipped, 5 subtests passed in 308.48s (0:05:08)`. QA lists the broker and optional protobuf skips. The [release checklist](../releases/studio-hardening.md) retains rollback instructions and outstanding site gates. Final artifact commits and clean-tree verification remain with the release owner. This sign-off grants no merge, deployment or publication authority.
