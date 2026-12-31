# Builder verification · 31 December 2026

[Operator walkthrough](../studio-agent-builder.md) · [G4 review](../reviews/studio-agent-builder.md) · [Independent QA](studio-agent-builder-independent.md) · [Security](studio-agent-builder-security.md)

Scope from 8f4063ab. Used Python with a temporary PostgreSQL cluster, loopback NATS and the repository Playwright with Chrome. Before wiring, the two HTTP tests failed on unsupported operations. The integrated server selection ran with `python -m pytest -o addopts= -q -rs tests/test_management_studio.py tests/test_studio_*.py`. The 39 focused builder tests are part of that selection.

```text
695 passed in 24.05s
24 configurations passed four-case suites and the output limit check
node apps/maple-web/tests/studio-agent-builder.mjs
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
node apps/maple-web/tests/studio-managed-agents.mjs
Managed agents passed · create, test, stage, independent review, promotion, execution, stop/start/restart, immutable revision, restore, clone, archive, role boundaries and reflow
node apps/maple-web/tests/studio-build-agents.mjs
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
node apps/maple-web/tests/studio-navigation.mjs
author 59 destinations checked
reviewer 59 destinations checked
Studio navigation passed: keyboard, themes, reflow and role boundaries
node apps/maple-web/tests/studio-shell-actions.mjs
Single navigation, agent inspection, scoped run export, health checks, traces and mobile access passed.
node apps/maple-web/tests/management-studio.mjs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

The matrix combined three patterns, two model profiles, two skills and two memory modes on the same warranty definition. Each combination exercised a grounded answer, refusal, missing citation and input limit. A separate 16-byte output limit forced an output refusal. HTTP coverage includes racing two batches for the same four work units, reviewer redaction, staging rejection after a failing assertion, and invocation of an older deployed version after a new save.

Chrome exercised failed assertions, correction, unsaved previews for new and existing agents, prompt and case controls, saved suite gating, review and unchanged deployments. Both themes were captured at 1280, 1440, 390 and 200% CSS zoom with reduced motion. Independent review reproduced an implicit preview on Enter. The corrected browser tests validated Enter with and without cases, explicit preview and an interrupted successful preview with retained fields and blocked retry. The builder and managed agent suites ran again after the keyboard fix. The builder suite ran again after adding the interrupted response case.

Existing asyncio deprecation warning observed. No screen reader, native browser zoom, full repository suite, live provider, production deployment or current Python advisory scan. A passing substring assertion only covers the supplied response text. Synthetic fixtures do not measure live model quality.
