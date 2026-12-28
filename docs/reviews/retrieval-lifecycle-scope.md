# Phase 40 · Independent scope review

Project Reviewer · 2026-12-28 · `9a7e01d3..dbc25c4c`

**PASS for the four acceptance criteria.** The [brief](../briefs/retrieval-lifecycle.md), [plan](../plans/retrieval-lifecycle.md) and [ADR 252](../adr/252-retrieval-lifecycle.md) agree on a private, offline, synthetic trial. No scope waiver is needed.

| Criterion | Evidence |
| --- | --- |
| 1. Scope and authorization | The trial reopens three scopes sharing a key and refuses wrong scope bindings. [Independent QA](../qa/retrieval-lifecycle-independent.md) verified which rows reached ranking and checked denied and revoked readers. |
| 2. Persistent retirement | The trial rejects stale revisions, retired key reuse and clock regression after restore. [Local verification](../qa/retrieval-lifecycle.md) covers four competing writers, capacity, deadline and interrupted deletion. Independent QA covers malformed inputs and storage permissions. |
| 3. Integrity and recovery | A current pin rejects a valid older copy. The fresh copy retains one survivor. [G4](retrieval-lifecycle.md) closed the index corruption blocker at dbc25c4c with eight regression cases. [Security](../qa/retrieval-lifecycle-security.md) rechecked the fix. |
| 4. Offline compatibility | The diff leaves existing retrievers, exports and dependencies unchanged. Independent QA ran the existing retrieval tests. My optimized run returned only the counters and result below. |

~~~console
$ python3 -BO -m tools.retrieval_lifecycle
{"passed":true,"restored_documents":1,"scopes":3}
~~~

The additional recovery test file isolates crash and rollback checks within criterion 2. README, CHANGELOG and the enterprise matrix point to the [operator guide](../retrieval-lifecycle.md). It explains the host's responsibility for the current pin, in-flight readers and historical copies, plus withdrawal without migration.

This signature covers scope only. Before merge, the release manager must confirm the completed local regression and static check record, committed gate artifacts, clean tree, unanimous council verdict and required hosted checks including the dependency audit.

## Final scope decision at b4cd3fc2

**PASS.** The only Python changes since dbc25c4c are the trial's fixed failure bytes and additional encoding coverage. These preserve criterion 4, including generic refusal outside POSIX. Criteria 1–3 and the public surface are unchanged.

I checked the completed local regression and static results for dbc25c4c and the [independent QA recheck](../qa/retrieval-lifecycle-independent.md) for b4cd3fc2. My local optimized subprocess runs with no arguments and with one unexpected argument produced the following encoding, exit code, stdout and stderr.

~~~text
utf-8 0 b'{"passed":true,"restored_documents":1,"scopes":3}\n' b''
utf-8 1 b'' b'Retrieval lifecycle failed\n'
utf-16 0 b'{"passed":true,"restored_documents":1,"scopes":3}\n' b''
utf-16 1 b'' b'Retrieval lifecycle failed\n'
~~~

Native Windows verification remains a hosted check. The merge conditions above still apply.
