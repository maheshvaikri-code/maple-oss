# Workspace and Time Travel council · 30 December 2026

Release Manager · Class L source integration · 30d59e23..54e711e2 · [PR 48](https://github.com/maheshvaikri-code/maple-oss/pull/48)

The owner authorized pushing and merging the outstanding branches into main. Seven stacked branch tips share a single history. The independent decisions below apply to the synthetic local preview. There is no collection of real customer records or regulated deployment in scope.

| Phase | Code Reviewer | Security Reviewer | QA Engineer | Project Reviewer |
|---|---|---|---|---|
| 46 | [Pass](../reviews/workspace.md) | [Approved](../qa/workspace-security.md) | [Pass](../qa/workspace-independent.md) | [Approved](../reviews/workspace-scope.md) |
| 47 | [Pass](../reviews/workspace47.md) | [Approved](../qa/workspace47-security.md) | [Pass](../qa/workspace47-independent.md) | [Approved](../reviews/workspace47-scope.md) |
| 48 | [Pass](../reviews/workspace48.md) | [Approved](../qa/workspace48-security.md) | [Pass](../qa/workspace48-independent.md) | [Approved](../reviews/workspace48-scope.md) |
| 49 | [Pass](../reviews/workspace49.md) | [Approved](../qa/workspace49-security.md) | [Pass](../qa/workspace49-independent.md) | [Approved](../reviews/workspace49-scope.md) |
| 50 | [Pass](../reviews/workspace50.md) | [Approved](../qa/workspace50-security.md) | [Pass](../qa/workspace50-independent.md) | [Approved](../reviews/workspace50-scope.md) |
| 51–57 | [Pass](../reviews/workspace51-57-recheck.md) | [Approved](../qa/workspace51-57-security-recheck.md) | [Pass](../qa/workspace51-57-independent.md) | [Approved](../reviews/workspace51-57-scope.md) |
| 58–65 | [Pass](../reviews/time-travel.md) | [Approved](../qa/time-travel-security.md) | [Pass](../qa/time-travel-independent.md) | [Approved](../reviews/time-travel-scope.md) |

The [Phase 49 regression](../qa/workspace49.md) recorded 7,110 passes with seven explained skips. The Phase 51–57 rechecks close the malformed submission blocker. The [final local qualification](../qa/time-travel.md) covers replay after field reordering and the subsequent focused regression.

**Unanimous for the local preview.** No unresolved major findings, blockers, waivers or vetoes. Merge only after hosted checks pass on the PR head. No package release, tag, deployment or expansion of execution authority.

## PR 48 browser correction

The Linux application job exposed wrapping of the Researcher label at 200% zoom. Increasing letter spacing locally reproduced the exact failure before the fix. The stage list now switches to paired rows at a wider container threshold and keeps words intact. The existing one-line check still runs at 1280 and 1440 with an extra wide-spacing pass and overflow checks. No theme or execution changes.

~~~text
AssertionError [ERR_ASSERTION]: Each stage name fits on a single line at 200% zoom
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
~~~

A follow-up G4 review identified status overflow inside a narrow row despite a correct page width. The new row-level regression failed before the correction. Flexible rows now let status text move below a label. The runtime suite passed again, and the reviewer cleared the change across 158–450px with both spacing variants at 200% zoom.

## macOS gateway startup

Eight hosted tests timed out starting Workspace. The [bounded diagnostic](https://github.com/maheshvaikri-code/maple-oss/actions/runs/52818128184/job/163497460665) located the wait inside socket.getfqdn during HTTPServer.server_bind. The shared local listener now binds directly through TCPServer and uses the actual numeric host and assigned port. It rejects non-loopback addresses before binding. Authentication and startup deadlines are unchanged. The temporary workflow probe was removed in favor of permanent tests for both profiles and refusal before bind.

~~~text
E               AssertionError: unexpected DNS lookup
2 failed, 12 deselected in 0.09s
2 passed, 12 deselected in 0.05s
15 passed in 0.21s
~~~

## Windows rejection handling

Hosted Windows reported WinError 10053 while clients waited for three rejected requests in Designer and Studio. The one-shot POST handlers now finish the response before discarding in-flight bytes. The discard stops after eight reads of at most 8 KiB each or a 200 ms total budget. It does not interpret rejected input. Original status, authorization and redaction tests remain in force. Local regression included the shared HTTP contract, Designer, Workspace, Studio and Time Travel.

~~~text
101 passed in 7.34s
~~~
