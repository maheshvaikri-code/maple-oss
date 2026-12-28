# Studio workbench · G6 scope review

27 December 2026 · Project Reviewer · `8bdcae3..a85a3d7`

**Signed for local integration of the [brief](../briefs/studio-workbench.md) and [plan](../plans/studio-workbench.md).** No unresolved major or blocking scope findings. [G4](studio-workbench.md) closed the incorrect-key logout and queue reset defects. [Security](../qa/studio-workbench-security.md) verified the correction through `5ea5299`. The remaining commit changed documentation and its screenshot only.

## Evidence against the brief

| Operator need | Evidence |
| --- | --- |
| Scoped workspace, history, blocked work and source reliability | [Independent QA](../qa/studio-workbench-independent.md) checked tenant visibility, pagination, redaction, delayed responses, keyboard retry after 503 and an empty queue. The [browser drill](../../apps/maple-web/tests/studio-workbench.mjs) checks revision history, workspace override refusal and separate approval and uncertainty filters. |
| Independent approval only in the disposable lab | Security checked distinct credentials and database authority. The browser drill verifies denial for authors, incorrect credentials, replay and uncertain work. The launcher exposes both keys to its operator, so two-person custody remains unproven. Policy review stays separate. |
| Native Evals and Observe | QA observed 95.00%, supplier-screening and 1380 tokens across the agent and workflow views. [Telemetry tests](../../tests/test_studio_telemetry.py) cover the projection. The author exercise checks exact output and tool order. Reporting covers the latest 15 minutes. |
| Native Connect and ecosystem utilities | QA searched 195 operation contracts, checked mailbox encoding and rejected malformed Web reports. The drill accepts an optional Bot sample or explicit absence. No provider operation is required. |
| Recovery and offline design | QA checked matching exports and wrong pins, graph simulation budget failure and five Harness scenarios. No restore, promotion or production write is authorized. |
| Existing workflows and presentation | QA inspected both themes down to 390 CSS pixels and exercised keyboard interaction. The 640px reflow test approximates zoom. The browser log includes Studio, Identity, Scheduler, Delivery, Agent lifecycle and Control Center. |

Observed excerpts from the supplied full regression, Studio and final browser logs, respectively

```text
6251 passed, 7 skipped, 5 subtests passed in 380.95s (0:06:20)
476 passed in 21.21s
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
```

## Remaining work and handoff

The [operator guide](../studio-workbench.md), ADR 244, README and changelog document this increment. [Application coverage](../studio-app-coverage.md), [core coverage](../studio-core-coverage.md) and [operator coverage](../studio-operator-coverage.md) retain the wider roadmap. Live connector deployment, provider actions, broader evaluation campaigns, active Web sessions, framework and protocol administration, production approvals, uncertain-effect resolution and recovery cutover remain outside this increment. No external release is authorized.

`git diff --check 8bdcae3..HEAD` emitted no diagnostics. Release Manager owns final lint and type evidence, filing the pending review and QA artifacts, and checking the working tree after assembly. This sign-off covers scope only.
