# Independent G5 verification of guardrail integrations

**QA verdict — PASS for the focused checks** on `09c2d03..725fa0c2638b1a183d420eb942963f59f3270ebe`. No blockers or flakes observed. Full regression, packaging and security sign-off remain separate gates. Private development only.

## Acceptance checks

Ran from the candidate worktree in the provided Python 3.12 environment against disposable local PostgreSQL. No external services or real connectors.

```text
$ python -m pytest -o addopts= -q $(git diff --name-only 09c2d03..725fa0c -- tests)
............................................................             [100%]
60 passed in 0.43s
```

Pytest also emitted a deprecation warning about the unset asyncio fixture loop scope.

| Brief and ADR 215 criterion | Executed evidence |
|---|---|
| Synthetic replay, approvals, blocked and missing edges | Harness tests and both Python examples from the integration guide. Independently repeated a fork with one nested child 50 times per case. All 50 succeeded without faults. All 50 sibling failures retained only the committed child edge. All 50 child failures retained no edges. |
| Decisions and charges across workers | Both PostgreSQL correlation cases exercised a review and resume, a replayed 40 nanoUSD charge and a scan for private data. The allowed operation ran once. The rejected operation had zero calls and required reconciliation. Observe tests checked conflicting metadata, storage failures, retention, isolation and usage across producers. |
| Enforcement and existing controls | Connect tests exercised approvals, credentials, tenant mismatch, registry, extension and graph adapters. Independent probes switched revision from v1 to v2 inside each observer. The audit ended in denial in both cases. |
| Observer safety | Local binding and observer tests exercised callback exceptions, authority loss and agent usage. Independent checks below distinguish a policy evaluation from actual dispatch. |

## Independent boundary probes

For a graph with one string input and no output fixtures, measured the input object with Python JSON defaults. For a self-loop, varied max_steps and counted observed node entries, then repeated with mandatory review and automatic approval. At 127 and 128 the workflow reached its own step limit. At 129 the simulator left review pending.

```text
guide 2/2
65535 completed
65536 completed
65537 fixture data exceeds replay limit
1023 1023 ()
1024 1024 ()
1025 1024 ('node.enter',)
127 127 failed
128 128 failed
129 128 interrupted
```

Projected increasing claim windows from two producers on one tenant ledger. Columns show window size and inserted rows by producer. Eight concurrent polls of sequences 2 through 257 inserted only the final missing claim. The ledger contained 257 events without the private actor and evidence canary. The final two lines show the observer revocation probe with dispatch counts, audit and callback payload.

```text
255 255 0
256 1 0
257 invalid transition window
overlap inserted 1
257 False
before denied 0 ['start', 'denied'] [('tool.before', 'allow', 'clear')]
after denied 1 ['start', 'denied'] [('tool.after', 'allow', 'clear')]
```

Verified the G4 documentation clarification using a granted synthetic operation, a 64-character first component, a dot and a variable second component with tool.before bound. Length includes the dot.

```text
127 ok
128 ok
129 denied
```
