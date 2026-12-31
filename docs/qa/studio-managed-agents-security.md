# G5 security review of managed agents

**Signed off for local synthetic use** by the independent Security Reviewer on c681ef1e..0a71cec6. No blocking findings against the managed agents brief and implementation plan. This review does not authorize external release.

## Boundaries checked

- The assets are private definitions, per-replica topics, approval evidence and shared work units. The authenticated Studio route and the browser forms are the entry points. The primary risks are unauthorized promotion, stale decisions and disclosure across roles or scopes.
- Studio validates local origin, bearer, request length and JSON before dispatch. The lab checks scope and holds its lock through revision checks, role checks, work admission and accounting. The reviewer alone decides. Promotion consumes approval for the tested, staged version and fixes release capacity. Retesting or changing staging invalidates an open review.
- The runtime uses fixed simulated profiles, literal topic substitution and in-process tools. No new command execution, file path, external endpoint or dynamic code evaluation. Topic refusal is a synthetic exercise. Isolation depends on the fixed fixtures. Definitions including prompts are deliberately visible to reviewers. Test and invocation outputs, traces and private memory stay out of reviewer snapshots. The bounded journal records command metadata.
- The browser escapes free text in markup, checks scope and sends revision-bound writes. The security review covers source and focused local tests. Visual and interaction checks belong to the browser QA report.

## Local evidence

Ran the following focused tests independently of coverage reporting after the initial run produced concurrent coverage database warnings. No coverage claim.

```text
$ python -m pytest -o addopts='' -q tests/test_studio_fleet_http.py tests/test_studio_fleet_runtime.py tests/test_studio_managed_fleet.py
..................................                                       [100%]
34 passed in 0.15s
$ python -m tools.design_references
26 design references verified
$ git diff --name-only c681ef1e..0a71cec6 | grep -Ec "requirements|pyproject|lock|package.json|Cargo.toml"
0
$ python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline)
found 0 vulnerabilities
```

No added dependencies. The offline npm result is limited by local advisory data. Python dependency consistency was checked. A Python advisory scan remains unverified because pip-audit was unavailable and the task excludes external lookups and installs.

A local pattern scan for private keys, common provider credentials, password and token assignments and credential-bearing URLs yielded the following counts across the changed files and outgoing patches.

```text
files 6
history 0
```

All six matches were unchanged assignments in tests/studio_lab.py and tools/management_studio.py using generated values, variables, request authorization or environment lookups. No embedded credentials identified.
