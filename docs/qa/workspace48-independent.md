# Independent G5 verification · Phase 48

**QA Engineer · 2026-12-29 · PASS for the local lab at 563e026a**

Reviewed against the Phase 48 brief, plan and ADR 261. The initial candidate was 0bbba307 over 57869def. The follow-up added a principal validation regression test. Security signs separately.

## Acceptance checks

| Brief | Exercise | Result |
|---|---|---|
| 1 | Two gateway processes, separate launch keys, red and blue, cross-role and cross-gateway denials, concurrent decisions, process restart | One approval and one conflict. Receipt persisted. Invalid principals failed before database access on the updated build. |
| 2 | Simultaneous authors, reviewer sync, active selection, changed pending revision | Bob retained his wording and selection. An explicit refresh exposed the replacement revision. |
| 3 | Handbook lookup, contextual follow-up, missing article, malformed model responses, replay | Local stub tests passed. Replay avoided duplicate model work. No live model was called. |
| 4 | Failed audit insert, update/delete/truncate attempts, 101 events, tenant filters, missing usage, zero and unknown cost | State and sequence rolled back together. Latest 100 retained in projection. Two stubbed calls totaled 120 input tokens, 16 output tokens and 16,800 nanoUSD. Studio excluded private text and caller IDs. |

## Execution evidence

Ran `python -m pytest -o addopts= -q tests/test_workspace_*.py` with MAPLE_TEST_POSTGRES=1 and a fresh private socket from tests.workspace_team_lab.cluster for each run. First line is the initial suite. The remaining two include the new regression. Pytest also warned about the unset asyncio_default_fixture_loop_scope.

```text
144 passed in 3.59s
145 passed in 3.64s
145 passed in 4.12s
```

Ran `python -m tools.design_references` and `node apps/maple-web/tests/workspace-team.mjs` with Chrome and repository Playwright 1.61.1. The unmodified browser test ran on 8a06bd20.

```text
26 design references verified
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
```

Additional in-memory browser checks during verification selected characters 2–6 in Bob's reply before Alice submitted, interrupted Studio refresh once, and rejected then resubmitted via a second gateway while Approve had focus. Actual output follows.

```text
Stale focus and selection retained
Studio interrupted refresh, retained snapshot, retry passed
Revision 2 held, approval disabled, focus returned to refresh, Enter revealed revision 4
```

Inspected light and dark screenshots of both surfaces at 1280, 1440, 360 and 720 × 450 CSS pixels. The last viewport simulated 200% reflow on a 1440 × 900 display. No document overflow observed. Browser-native zoom was outside this check.

No further QA defects found. Scope was focused Workspace regression and local browser verification only.

## Explicit model recheck · 563e026a

Repeated the focused suite twice on new disposable clusters. The response mismatch test rejected substitution. A CLI probe intercepted Team.open before startup. An upgrade probe ran the original 8a06bd20 installer and writer in memory, created an unidentified model event, then ran the new installer twice before a stubbed 1.7B turn. The previous event matched its original projection exactly. A Chrome rerun supplied scripted Studio model fields on refresh to check all three display cases. No live Qwen requests.

```text
146 passed in 3.66s
146 passed in 3.74s
CLI: off, qwen3-8b shorthand, explicit qwen3-1.7b passed
8a06bd20 migration installed twice: legacy event unchanged, new event qwen3-1.7b
Studio fixture labels: Unknown, qwen3-1.7b, No
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
```
