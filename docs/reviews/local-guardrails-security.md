# G5 security review of local guarded execution

**Veto at 9ffad64** for stages 2–4 of the [plan](../plans/guardrails-graph-workflows.md), reviewed from c061f92 against [ADR 213](../adr/213-local-guarded-execution.md).

## High · Branches share mutable resume data after authorization

In `maple/autonomy/workflow.py`, resume checks a detached copy but forwards the caller's original object into execution (1379). The sequential context (1463–1472) and branch contexts (1724–1731) retain that reference. Each branch passes preflight before either runs. Even trusted handlers doing ordinary normalization can therefore change a sibling's approved input and the caller's data.

A synthetic in-memory fork paused at start. Resume supplied an amount of 10. The right branch logged its node entry check, then waited on an event while the left branch changed its own context amount to 12 and set the event. The right handler logged its input. The last line shows the returned status and caller's original dictionary.

```text
right checked {'amount': 10}
right received {'amount': 12}
completed {'amount': 12}
```

Snapshot bounded JSON once before guarded resume. Give the sequential handler and every branch independent copies of that snapshot. Add a deterministic test that the caller and sibling retain 10. Recheck before sign-off.

## Other evidence

Host code, the reviewer and stores are trusted. The graph selects registered handlers and named routes, with limits on JSON length, graph nesting, steps and fan-out. No dynamic code, SQL, shell or file path is constructed from the definition. Decisions block on callback errors, and single-use approval consumption holds the ledger lock. Guarded agent paths suppress chunk publication and payload-bearing decision logs. The host must enforce reviewer authentication and one owner per run. WorkflowGuard projects state facts and counters. It includes resume data in the approval digest but does not expose it as a policy fact.

A pattern scan for private key markers, AWS, GitHub and API tokens and credentialed URLs found zero added matches across the outgoing commits. Six tracked-file matches were fixture URLs, a public example key, assertions and a scanner pattern. Bandit on the five changed production modules and focused pytest across the five new autonomy test files reported

```text
bandit exit 0
============================= 106 passed in 2.71s ==============================
```

No dependency declaration or lock changes since e234784. The previous [hosted dependency audit](https://github.com/maheshvaikri-code/maple-oss/actions/runs/51879441696) is historical evidence only. This local review excluded external calls. A current advisory scan remains outstanding.
