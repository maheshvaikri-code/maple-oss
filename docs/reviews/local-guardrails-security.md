# G5 security review of local guarded execution

**G5 security sign-off at 1c30d4a** for stages 2–4 of the [plan](../plans/guardrails-graph-workflows.md), reviewed from c061f92 against [ADR 213](../adr/213-local-guarded-execution.md).

The original veto at 9ffad64 is resolved. This verdict covers local execution under the documented host and store trust assumptions.

## Reverification at 1c30d4a

Guarded resume takes a bounded snapshot before checking policy. Each sequential handler and branch receives an independent copy. The original event-synchronized probe now reports

```text
right checked {'amount': 10}
right received {'amount': 10}
completed {'amount': 10}
```

Reviewed checkpoint version preservation across branch pause, denial on missing guards, guarded graph identity, child input binding and visit counts derived from committed history. The five focused test modules and Bandit on the five changed production modules reported

```text
111 passed in 0.14s
bandit exit 0
```

The outgoing fix commits had zero added secret-pattern matches. I inspected the existing security-main CI log at 7783d26. No dependency manifest or lockfile differences appeared between that revision and 1c30d4a. The saved audit reported

```text
No known vulnerabilities found
```

This review used the saved audit without making external calls.

## Resolved high finding at 9ffad64 · Branches shared mutable resume data after authorization

In `maple/autonomy/workflow.py`, resume checks a detached copy but forwards the caller's original object into execution (1379). The sequential context (1463–1472) and branch contexts (1724–1731) retain that reference. Each branch passes preflight before either runs. Even trusted handlers doing ordinary normalization can therefore change a sibling's approved input and the caller's data.

A synthetic in-memory fork paused at start. Resume supplied an amount of 10. The right branch logged its node entry check, then waited on an event while the left branch changed its own context amount to 12 and set the event. The right handler logged its input. The last line shows the returned status and caller's original dictionary.

```text
right checked {'amount': 10}
right received {'amount': 12}
completed {'amount': 12}
```

Snapshot bounded JSON once before guarded resume. Give the sequential handler and every branch independent copies of that snapshot. Add a deterministic test that the caller and sibling retain 10. Recheck before sign-off.

## Initial evidence at 9ffad64

Host code, the reviewer and stores are trusted. The graph selects registered handlers and named routes, with limits on JSON length, graph nesting, steps and fan-out. No dynamic code, SQL, shell or file path is constructed from the definition. Decisions block on callback errors, and single-use approval consumption holds the ledger lock. Guarded agent paths suppress chunk publication and payload-bearing decision logs. The host must enforce reviewer authentication and one owner per run. WorkflowGuard projects state facts and counters. It includes resume data in the approval digest but does not expose it as a policy fact.

A pattern scan for private key markers, AWS, GitHub and API tokens and credentialed URLs found zero added matches across the outgoing commits. Six tracked-file matches were fixture URLs, a public example key, assertions and a scanner pattern. Bandit on the five changed production modules and focused pytest across the five new autonomy test files reported

```text
bandit exit 0
============================= 106 passed in 2.71s ==============================
```

## G5 security sign-off at 8412478

Reviewed the incremental changes since 1c30d4a. Only transition saves already include the current visit in completed history. A synthetic checkpoint.save rule denied the second visit even with visit_count set to zero in caller state. The stored count remained at one. A checkpoint policy controls persistence. Use node.enter to stop the handler itself.

The five focused modules passed, Bandit found no medium or high issues in workflow.py, and the outgoing secret-pattern scan found zero new matches. No dependency declarations changed.

```text
BOUNDARY_DENIED
{'visit_count': 0, 'count': 1}
112 passed in 0.17s
bandit exit 0
```
