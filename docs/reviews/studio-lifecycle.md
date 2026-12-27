# G4 review of Studio lifecycle

[ROLE: Code Reviewer] · Class L · 2026-12-27 · enterprise and startup profiles enabled

Reviewed `f897239..f312be5` against the [brief](../briefs/studio-lifecycle.md), [plan](../plans/studio-lifecycle.md) and [ADR 240](../adr/240-studio-lifecycle.md).

## Findings

| Severity | Location | Finding | Remedy | Status |
|---|---|---|---|---|
| MAJOR | `tools/_studio_lifecycle.py:362–364` | The host ordering penalizes only the immediately previous host. Two unavailable hosts can consume every attempt while a compatible third host stays idle. With quota one, later jobs repeat the same choices. | Choose the next free compatible host after the previous host in sorted order, wrapping when needed. Cover three hosts and three attempts in a durable regression test. | Fixed and verified at `1ef30ec` |

## Evidence

Ran `bash /tmp/maple22qa/target` on private PostgreSQL. Pytest also warned about the unset asyncio fixture loop scope.

```text
..........................                                               [100%]
26 passed in 6.83s
```

On another private PostgreSQL instance, installed three single-slot square hosts a, b and c for demo with quota one and three attempts. Submitted one square job, acquired a 60-second local lease and repeated claim and finish with success exactly when the host equaled c. Printed attempt, host and the final report.

```text
1 a
2 b
3 a
{'version': 0, 'paused': False, 'revoked': False, 'staged': False, 'pending': None, 'generation': 1, 'epoch': 1, 'live': True, 'events': [], 'queued': 0, 'running': 0, 'done': 0, 'failed': 1}
```

## Scope and verdict

Checked batch replay, lease takeover, reservation identity, pause and deferral, controller credentials, event redaction, managed role checks, worker cleanup, Studio controls and tests. The diff keeps the public SDK untouched. Browser execution, physical failover, capacity measurements and release documentation remain separate verification work. `git diff --check f897239..f312be5` emitted no diagnostics.

Initial verdict at `f312be5` was return to G3.

## G4 re-review at 1ef30ec

The follow-up changes only host choice and the durable regression test. First attempts distribute by job sequence across free compatible hosts. A retry walks forward from the previous host and wraps to the first candidate. The existing quota and single-slot checks remain intact. The new test checks recovery through the third host and distribution across a later batch.

Reran the same PostgreSQL probe and `bash /tmp/maple22qa/target`. The asyncio configuration warning remains.

```text
1 a
2 b
3 c
{'version': 0, 'paused': False, 'revoked': False, 'staged': False, 'pending': None, 'generation': 1, 'epoch': 1, 'live': True, 'events': [], 'queued': 0, 'running': 0, 'done': 1, 'failed': 0}

...........................                                              [100%]
27 passed in 6.90s
```

`git diff --check f897239..1ef30ec` emitted no diagnostics.

**G4 pass at 1ef30ec.** The recovery finding is resolved. No open blockers or major findings remain for this code review.
