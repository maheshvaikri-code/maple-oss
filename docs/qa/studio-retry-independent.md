# Independent G5 QA · Studio policy refresh

QA Engineer · 2026-12-29 · Candidate `86f5d310ebb735ddb243b0b4163ee248a22dbc48` against `b5b5e252`. Chrome, repository Playwright, disposable native PostgreSQL and local identity provider.

## Acceptance and adversarial checks

| Exercise | Observed |
| --- | --- |
| Retain an unsaved `/v1/jobs` rule and navigate back from Operations with the snapshot held | Draft remained visible, main was inert and busy, and Discard was absent from the accessible controls. Main regained focus on release. |
| Return a single snapshot 503 | The stale message appeared, the guard cleared and the unsaved rule remained. |
| Hold the next snapshot from Retry | The same guard assertions passed. On release, focus returned, stale text cleared, the rule remained and Discard opened the confirmation. Discard draft succeeded. |
| Wait for automatic Operations polling with the draft pending | A real sample replaced the partial result. The guard did not prevent polling. |

The diff preserves the Workbench exception and excludes automatic and initial no-data reads from the new policy condition. The native journey exercises sign-in. Workbench was checked by inspection only. No timeouts changed.

## Unmodified regression run

```text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/studio-directory.mjs --native
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
```

Exit code 0. Security review is separate.

## Direct Refresh probe

A separate in-memory Playwright check created the same draft, held the toolbar Refresh snapshot and applied the same inert, busy, focus and confirmation assertions. The first screenshot helper failed with `Error: Please use browser.newContext()`. Moving screenshot processing to a separate browser page resolved the harness error. The focused check exited 0 with the following output.

```text
Manual Refresh held and released
```

Inspected eight viewport captures of the pending refresh in light and dark at 1440, 1280, 1280 with 200% CSS zoom and 390 pixels. The refresh status and policy heading remained visible without overlap.

**G5 QA decision — PASS.** No product defects found in this scope.
