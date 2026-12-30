# Phase 50 verification · 30 December 2026

Local synthetic qualification on macOS. Base 1dc8cebc. Python implementation through d6f7d390, final browser changes through f1f23fc6. No live model, hosted CI, external provider, production deployment, multi-host test or sustained load trial. Registry publication and current advisory checks remain outside this result.

## Local suites

The full Python suite ran with disposable PostgreSQL and NATS. Four skips were conditional broker cases and three required unavailable protobuf. The focused suite covered Workspace, Management Studio and workflow checks. The five runtime integration tests are a subset.

```text
7131 passed, 7 skipped, 5 subtests passed in 408.06s (0:06:48)
208 passed in 20.73s
5 passed in 10.28s
```

Black, isort, flake8, mypy and Bandit ran over the eleven changed Python files. Repository checks included license headers and README structure.

```text
11 files would be left unchanged.
0
Success: no issues found in 11 source files
All 239 files have proper license headers
README has all 5 required sections
```

## Recovery

The pure router exited during a claim. A replacement reclaimed it. A delayed evaluator allowed streamed progress before completion, a timeout and recovery through another gateway. An invalid simulated model response made a single attempt and stopped without a draft. The successful simulated response reported 12 input and 7 output tokens, or 3,300 nanoUSD at test rates.

In a separate disposable drill the first gateway died after research. The other gateway respected the original lease. Observed output follows.

```text
Gateway stopped after streamed research. Second author saw no resume action. Live lease blocked premature resume.
Same author resumed on the second gateway after lease expiry. One saved answer with 11 events.
```

## Browser checks

Run the workspace, workspace-team, workspace-enterprise, workspace-runtime and management-studio scripts under apps/maple-web/tests with Node and the repository Playwright setup. Set MAPLE_AXE_PATH to a local axe.min.js and MAPLE_WORKSPACE_SHOTS to a private directory for the enterprise and runtime checks. Reviewed both themes at 1440, 1280, 640 and 360 pixels, reduced motion, keyboard and CSS zoom. Automated accessibility checks do not replace assistive technology testing.

Runtime and Enterprise ran again after the status change. The other profiles ran earlier in this phase. The final two lines come from a local identity simulation and running the SDK example extracted from the guide.

```text
Runtime passed: three streamed worker stages, exact review, SDK 1.0.0, replay, abort, truncated and invalid frames, themes, zoom and logout.
Enterprise passed: SDK, history search, agent chart, review inbox, archive and restore, attachment, failure recovery, isolated budgets, stale writes, themes, reflow and logout.
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
Team passed: two gateways, retained edit, automatic review sync, same receipt, tenant isolation, read-only Studio history, mobile fit, logout.
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Chrome synthetic redirect, TLS token exchange, PKCE, signed identity, callback cleanup and logout passed.
SDK guide example saved one answer.
```

The regression checks caught stale Ask controls, lost stage indicators on replay, teal primary actions and green draft labels. The palette assertions sample the root canvas, desk surface, primary button and label. The transparent body is not the painted canvas. Both theme choices survive same-tab reload after logout. See [runtime](workspace50.png), [Enterprise](workspace50-enterprise.png), [independent QA](workspace50-independent.md), [security](workspace50-security.md) and [code review](../reviews/workspace50.md).
