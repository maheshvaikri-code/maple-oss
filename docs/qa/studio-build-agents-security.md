# G5 security review — Build Agents

**Signed off for the local lab** at `f7ea4216..563130ea`. No blocking security findings in the five changed files. The existing server enforces author access, tenant and workspace scope, quotas, feature flags and revision checks on writes. Registrations remain read-only. The browser checks scope and command results before displaying them, requires confirmation for staging and rollback, and stops on ambiguous writes without replay.

The HTML templates escape draft, topic, prompt and evidence text. Quota counts come from server-maintained integers. The shared request helper uses a 15-second timeout and refuses redirects. The test starts a local process with separate arguments and keeps temporary keys out of console output. Manual review and a pattern scan of both commits found no embedded credentials or private URLs. Reviewed implementation paths matched the working tree. No dependency or lockfile changes.

## Local evidence

```text
$ python3 -m tools.design_references
26 design references verified
$ (cd apps/maple-web && npm audit --offline)
found 0 vulnerabilities
$ .venv/bin/python -m pytest -q tests/test_studio_ecosystem.py
tests/test_studio_ecosystem.py ......                                    [100%]
============================== 6 passed in 4.25s ===============================
```

The offline audit has no assurance of current advisory coverage. The browser run in this reviewer shell stopped at lab startup with `FileNotFoundError: [Errno 2] No such file or directory: 'initdb'`. Browser and screenshot verification belong to the separate QA report.
