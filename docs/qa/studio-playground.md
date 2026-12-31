# G5 · Agent Playground

Local Python suite with disposable PostgreSQL and loopback NATS, followed by repository Playwright with Chrome. Independent QA flagged lost keyboard focus. The corrected candidate restored triggering button focus on all six previews and refresh focus after uncertainty. Independent QA and security passed. [Code review](../reviews/studio-playground.md).

Inspected comparison and suite captures in light and dark at 1280 and 1440, mobile 390 and 200% CSS zoom with reduced motion. Checked two versions, unchanged saved evidence, temporary bindings, missing citations, refusal and input limits, workspace mismatch and history clearing. No native browser zoom, screen reader, external provider or production run.

```text
python -m pytest -o addopts= -q -rs tests/test_management_studio.py tests/test_studio_*.py
695 passed in 26.89s
node apps/maple-web/tests/studio-playground.mjs
Playground passed · version comparison, temporary bindings, suite, UTF-8, work accounting, stale revision, lost receipt, history, reviewer isolation, themes, zoom and mobile
node apps/maple-web/tests/studio-component-actions.mjs
Studio component actions passed
node apps/maple-web/tests/studio-agent-builder.mjs
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
node apps/maple-web/tests/studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
node apps/maple-web/tests/studio-ecosystem.mjs
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
```

## Shared practice correction

The existing practice API returned HTTP 200 for run, evaluation, staging, smoke and revert. The previous UI failed the new topic-retention check after a successful run.

```text
AssertionError [ERR_ASSERTION]: Expected values to be strictly equal:

'evaluate' !== 'run'
```

The revised Playground test checks missing citations, UTF-8 validation, retained topic, heading focus, matching panel bounds and heading insets, direct evaluation, staging, smoke and revert after managed previews. Inspected the practice panel at 1280 and 1440, 390 and 200% CSS zoom in both themes. Independent browser QA and security checks passed. Results from the updated Playground and related browser suites follow.

```text
Playground passed · version comparison, temporary bindings, suite, UTF-8, work accounting, stale revision, lost receipt, history, reviewer isolation, themes, zoom and mobile
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
Studio component actions passed
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
```
