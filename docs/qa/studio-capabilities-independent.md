# Independent Studio verification

**QA Engineer · 2026-12-27 · Targeted checks passed** for the Studio build at `5a6e408` against `00bf9f0`. The three inventory drafts were present in the working tree only. Include them before release. Local Markdown path checks found no missing files among 84 application, 69 operator and 78 core references. This checks paths only.

Chrome and the disposable PostgreSQL lab exercised keyboard entry, 30 capabilities, scope and text filtering, markup input, empty results, clear and refocus, assigned runs, filtered run details, refresh, failure recovery and directory isolation. I inspected both themes at 1440, 1280, 1280 with 200% CSS zoom and 390 pixels. No overlapping controls or page overflow observed. The toggle changed the canvas between `#f8f7f2` and `#141415` and updated its pressed state.

## Local output

```text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/management-studio.mjs
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
$ node apps/maple-web/tests/studio-directory.mjs
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
$ COVERAGE_FILE=/tmp/maple-qa25-shots/.coverage python -m pytest -q tests/test_management_studio.py
============================== 11 passed in 5.58s ==============================
```

An initial run passed all 11 tests but coverage reporting failed on the shared SQLite file. An isolated coverage file resolved reporting. Full regression, screen reader testing, website parity and security sign-off are outside these targeted checks.
