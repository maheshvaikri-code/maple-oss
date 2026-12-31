# Agent Harness verification

A disposable unified lab ran the page against the real synthetic Agent Harness with shared work accounting. Chrome was checked with reduced motion, keyboard navigation and screenshots at 1440, 1280, 390 and 200% CSS zoom in both themes. No external provider, production actions or screen reader tests. The standalone lab exercises review and branching independently of the one-shot Management Studio exercise.

Before the recovery fix the interrupted-response check failed with the following assertion.

```text
AssertionError [ERR_ASSERTION]: failed refresh cannot unlock work
```

The corrected test now requires a successful state read after the interrupted response. [Independent review](../reviews/studio-harness.md) cleared the correction.

```text
python -m pytest -o addopts= -q -rs tests/agent_harness tests/test_studio_exercises.py tests/test_studio_ecosystem.py
114 passed in 1.38s
python apps/maple-web/agent_lab.py --check
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
node apps/maple-web/tests/studio-harness.mjs
Agent Harness passed · all three offline exercises, eight-receipt limit, goal reuse, lost reply, quota, withheld output, reviewer isolation, keyboard, themes, zoom and reflow
node apps/maple-web/tests/studio-component-actions.mjs
Studio component actions passed
node apps/maple-web/tests/studio-ecosystem.mjs
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
node apps/maple-web/tests/studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
node apps/maple-web/tests/studio-playground.mjs
Playground passed · version comparison, temporary bindings, suite, UTF-8, work accounting, stale revision, lost receipt, history, reviewer isolation, themes, zoom and mobile
```
