# Management Studio PR 35 merge review

[ROLE: Code Reviewer] · Independent G4 · 2026-12-27 · Enterprise source merge to main

**Pass for `00bf9f0..d0a4773`.** No open blocker or major finding. This sign-off covers the reviewed source range only. Release, deployment and changes outside the range remain outside this decision.

## Scope and findings

I compared the capabilities, workbench and Studio 27–29 briefs and plans with the integrated diff and checked the five prior G4 reports. I focused on interactions across phases.

- The HTTP handler restricts workspace routes to StudioData, checks author access for sandbox preparation and requires explicit host callbacks without managed identity for the lab mutations. Optional bindings preserve the existing constructor defaults.
- History applies the workspace filter before pagination. Investigation joins by run identity and workflow. Trends validates ledger scope and retained records before filtering and carries retention coverage into each bucket.
- Submission review recomputes the scoped proposal digest, validates the complete editor graph and consumes the decision under lock before synthetic dispatch. Regression cases cover malformed graphs, stale policy, contention and failed execution.
- Earlier findings on keyboard focus, secondary-key refusal, draft preservation, review readiness, campaign claims and graph limits have documented corrections. The browser workflow adds four integrated suites. The changelog and operator guides describe the lab boundary.

## Independent evidence

`git diff --check 00bf9f0..d0a4773` exited 0 without output. I ran the Studio tests with the local PostgreSQL binaries. Pytest also warned about the unset asyncio fixture loop scope.

```text
$ MAPLE_TEST_POSTGRES=1 python -m pytest -p no:cacheprovider -q -o addopts= tests/test_studio_*.py tests/test_management_studio.py
530 passed in 31.49s
$ python -m tools.design_references
26 design references verified
```

The initial Node launch failed with `ERR_MODULE_NOT_FOUND` for Playwright. I resolved the pinned 1.61.1 package from the local maple-web worktree with a Node module resolution hook. Chrome ran this checkout’s unchanged `apps/maple-web/tests/studio-operations29.mjs` against the disposable lab. I inspected Run status screenshots in both themes at 1440, 1280, 1280 with 200% zoom and 360 pixels. Navigation reflows, and run states retain their text labels.

```text
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
```
