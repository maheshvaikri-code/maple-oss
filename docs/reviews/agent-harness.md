# Agent Harness G4 review

Code Reviewer · 2026-12-30 · `1621dd59..490ddc19`

Reviewed the [brief](../briefs/agent-harness.md), [integration contract](../plans/agent-harness.md), [qualification plan](../plans/agent-harness-qualification.md) and [ADR 268](../adr/268-agent-harness.md).

## Findings

| Severity | Location | Finding and correction | Resolution |
|---|---|---|---|
| Major | `maple/agent_harness/_host.py:91–150`, `tools/studio/agents.js:104–119` | Runner responses include all frame text before review and after denial. This breaks brief criterion 2. Filter every runner response, including idempotent submissions and branches, retaining metadata until approval. Keep full evidence available to independent reviewers. Test Python and browser access across these states. | Open |
| Minor | `CHANGELOG.md`, operator guide | The reviewed range contains a plan and ADR but lacks a user guide and changelog entry. Document startup, trust assumptions, recovery and approval semantics before release. | Open |

## Evidence

`.venv/bin/python -m pytest -o addopts= tests/agent_harness` emitted a pytest-asyncio fixture loop scope deprecation warning. Output excerpt follows.

```text
collected 94 items

tests/agent_harness/test_engine.py ..................................... [ 39%]
......                                                                   [ 45%]
tests/agent_harness/test_host.py ........                                [ 54%]
tests/agent_harness/test_journal.py .................................... [ 92%]
.......                                                                  [100%]

============================== 94 passed in 0.48s ==============================
```

Using a disposable synthetic host, Alice submitted Review access and ran revisions 0 and 2. Robin denied revision 4. Printing the last frame from Alice's second step and then her history produced

```text
Policy verified (8 words). Request independent sign-off.
[('denied', 'Policy verified (8 words). Request independent sign-off.')]
```

The host test expects this preapproval visibility. The passing suite therefore misses the release boundary. The review also checked SQLite transition serialization, actor and tenant checks, fallback timing, context compaction, the fixed word counter and the existing provider creation path. Browser qualification and measured load evidence remain separate G5 checks.

## Verdict

Return to G3 for the approval boundary and regression coverage.

## G4 follow-up at eef2c8d5

Both initial findings are closed. In `b8eb8875` the host filters runner frames for submission, step, history, replay and branch responses, including redeliveries. Reviewers retain evidence and a completed decision releases it. Repeating the original check produced

```text
Output withheld until approval.
[('denied', 'Output withheld until approval.')]
```

In `eef2c8d5` the changelog and [operator guide](../agent-harness.md) cover startup, trust, review, cost and recovery. I inspected the reviewer screenshot and executed the guide's Python example. Its output was

```text
Compare the tracking reference with the dispatch log.
completed 72
```

I ran the following from the repository root with the existing virtual environment.

```sh
export PYTHONPATH="$PWD/apps/maple-web:$PWD:$PWD/apps/maple-bot/src"
.venv/bin/python -m pytest -o addopts= tests/agent_harness apps/maple-web/tests/test_agent_lab.py
.venv/bin/python apps/maple-web/agent_lab.py --check
```

The existing pytest-asyncio warning remained. Output excerpt follows.

```text
============================== 97 passed in 0.60s ==============================
Studio passed: sign-in, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```

**G4 passed.** Code Reviewer signs off for G5. The separate qualification report remains a G5 deliverable.
