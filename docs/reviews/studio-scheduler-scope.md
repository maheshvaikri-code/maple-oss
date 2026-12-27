# Phase 21 • Independent G6 entry

Private synthetic preview approved. This record transcribes the independent Project Reviewer decision for eb82941..b1dde58. The first scope session stalled. A fresh read-only reviewer compared the brief, diff, reviews and release records without rerunning tests.

| Criterion | Evidence accepted |
| --- | --- |
| 1 | [Controller contention](../qa/studio-scheduler-independent.md) and [fenced local replica recovery](../qa/studio-scheduler.md) |
| 2 | Pinned SSH and correlated worker results, malformed frames and replay, real DurableWorker execution |
| 3 | [Physical handoff](../qa/studio-scheduler-site.md) with 12 completions and one retry on a different host |
| 4 | Managed two-account Playwright checks and server refusal tests |
| 5 | SQLite and public SDK preserved, [operating steps](../studio-scheduler.md) and [withdrawal](../releases/studio-scheduler.md) recorded |

G4 closed the execution-binding defect. G5 reported the following result on runtime 3136005. Subsequent changes were documentation only.

~~~text
6126 passed, 7 skipped, 5 subtests passed in 320.96s (0:05:20)
~~~

Resume requires a fresh run after lease expiry. Physical controller or database takeover, production isolation, human accessibility testing, soak, merge and external release remain outside this sign-off.
