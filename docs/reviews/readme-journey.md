# G4 review of the MAPLE README

**Code Reviewer · 2026-12-30 · 4156b6a4..0fb78e77 · [Plan](../plans/readme-journey.md)**

**Pass for source merge subject to hosted checks.** No blockers or major findings. The change stays within the guide, changelog and plan. The introduction distinguishes the multi-worker screenshot from the single-process exercise. The review sequence matches the Workspace HTTP contract, and the SDK and Time Travel descriptions preserve their preview and synthetic execution limits.

**Optional wording nit** at README.md lines 127 and 237. Both invite readers to echo the same sign-in question. Keep the first invitation and shorten the second to the classifier link.

## Local evidence

Compared heading sets and translation links with Python using both Git revisions, then executed the first Python block from the candidate.

```text
60 original headings retained
translation links unchanged
worker Hello, MAPLE!
```

`git diff --check 4156b6a4..0fb78e77` was silent. The HTTP tests emitted a pytest-asyncio fixture scope deprecation warning.

```console
$ .venv/bin/python -m pytest -o addopts= -p no:cacheprovider -q tests/test_workspace_http.py
..........                                                               [100%]
10 passed in 0.26s
```
