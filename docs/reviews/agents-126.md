# G4 review of MAPLE Agents 113–126

Code Reviewer · 2026-12-31 · `16012c80..c25a97e7`

Reviewed against the [brief](../briefs/agents.md), [work packages](../plans/agents.md) and [acceptance matrix](../plans/agents-qualification.md).

**Final verdict — G4 passed.** The recall issue was resolved in `c5d06582` and Studio was rechecked at `b5724a15`. Both rechecks are recorded below.

## Initial verdict at `c25a97e7`

Return to G3. One open blocker affects phases 118–120.

## Findings

**[BLOCKER] Trailing whitespace creates duplicate evidence or prevents recall.** In `maple/agents/_context.py`, Knowledge.add sends the complete text to TextChunker. Its overlap logic in `maple/autonomy/retrieval.py` advances from the trimmed end and keeps slicing the same final window when trailing whitespace remains. A single short line ending with a newline yields spurious hits. A valid 1,024-byte event can exhaust the 100-chunk budget on its own. Memory.recall then fails for the whole scope.

Normalize the indexed representation before chunking. Preserve original memory records when returning ranked results. Regression tests should include a short line with a final newline, a full-size record ending with a space and recall after reopening a full 64-event history.

Local probe with an empty Knowledge instance per input and a temporary SQLite file for Memory. For each string, add source `doc`, then search for the second word. Store the first string as one event and recall `review`. Inputs in order are `"billing review\n"`, `"abc " * 256` and `"abc " * 255 + "abc"`. Actual output follows.

```text
15 ['review', 'review', 'billing review']
1024 ValueError('Could not complete document ingestion')
1023 ok
('review', 'review', 'billing review')
```

## Scope and checks

The diff keeps the opt-in package separate from maple.agent, reuses native execution and adds no dependency. Checked explicit model selection, tool registration, validation and quotas, template history, retrieval, scoped persistence, composition limits, simulated previews, session checks and Studio state transitions. Inspected the Chrome preview screenshots at widths 360, 1280 and 1440 and 200% zoom in light and dark themes, plus loading and failure. No additional blocking findings. Wheel qualification and release paperwork remain separate gates.

`git diff --check 16012c80..c25a97e7` produced no output.

`.venv/bin/python -m pytest -q tests/test_agents_*.py` reported the following final line. Pytest also issued an asyncio fixture loop scope deprecation warning.

```text
============================== 68 passed in 3.46s ==============================
```

`python3 -m tools.design_references`

```text
26 design references verified
```

`MAPLE_AGENT_SHOTS="$shots" PYTHONPATH=. .venv/bin/python apps/maple-web/agent_lab.py --check`

```text
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```

## G4 recheck at `c5d06582`

**Pass.** The blocker above is resolved. No open blockers or major findings remain. This verdict supersedes the initial return to G3.

Reviewed `868a63cc..c5d06582`. Knowledge strips trailing whitespace before chunking. Memory uses the ranked source index to return the original stored string. The regression tests include full-size records, reopening a complete history, single-hit retrieval and JSON depth limits. The diff passed `git diff --check`.

Reran the original probe. Each input yielded exactly one hit matching its right-trimmed text. The stored newline survived recall. After adding 64 copies of `"abc " * 256` and reopening the database, all 64 records matched the original byte for byte at limit 64. The final two lines show the history count and default recall lengths.

```text
15 ['billing review']
1024 ok
1023 ok
('billing review\n',)
64
[1024, 1024, 1024]
```

`.venv/bin/python -m pytest --no-cov -q tests/test_agents_*.py` emitted the same asyncio deprecation warning and finished with

```text
============================== 71 passed in 0.16s ==============================
```

## Studio recheck at `b5724a15`

**G4 pass.** Reviewed `c7aa9f16..b5724a15` and found no new issues. The inspector uses keyboard-operable buttons and reports planned or completed status in text. Changing the selection restores the planned state. The browser test rejects a response for the wrong pattern and checks selection, focus, retries and sign-out.

Applied the pinned Taste, Impeccable and Emil guidance in order. Inspected light and dark Chrome captures at 1280, 1440, 360 and 200% zoom, plus empty, loading, failed and stale views. Stage controls stack on mobile. The documented screenshot matched the fresh light 1280 capture byte for byte with `cmp`. The diff passed `git diff --check`.

`python3 -m tools.design_references` and `MAPLE_AGENT_SHOTS="$shots" PYTHONPATH=. .venv/bin/python apps/maple-web/agent_lab.py --check` produced

```text
26 design references verified
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```
