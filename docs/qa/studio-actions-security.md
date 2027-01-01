# Studio actions security review

**Local synthetic scope approved** for `6e4b2eb6..409d328e`. No blocking security finding. Reviewed the action brief and both plans. The highest risks are unauthorized changes to another workspace, disclosure of user text and accidental release of a simulated network job.

- The existing authenticated endpoint checks origin. Lab.request checks the workspace and author role on mutations and hides controls and results from reviewers. Serialized revision checks precede changes. Feature checks, budget enforcement and the bounded journal remain server-side.
- Commands use exact fields, bounded integers with boolean exclusion, UTF-8 byte caps and fixed host imports. Workspace supplies a document and no MCP port. The underlying handler additionally limits questions to 500 trimmed characters. Web evaluates fixed offers. Network uses temporary storage and requires the review state before reporting success. No new shell, SQL, executable template, credential store or user-selected endpoint.
- The UI uses escaped template values or text nodes for user input. Run downloads select metadata and task fields explicitly. Journal records exclude document contents. Only synthetic data belongs in this lab.

## Local evidence

`python -m pytest -q tests/test_studio_lab_controls.py` exercised authorization refusals, stale revisions, input validation, optional hosts, review state, quota and rollback.

```text
tests/test_studio_lab_controls.py .......                                [100%]
============================== 7 passed in 6.38s ===============================
```

Targeted pattern counts for GitHub, AWS and API tokens, private key headers and credential-bearing URLs in outgoing commit additions and changed working files, respectively, were

```text
0
0
```

No dependency or lockfile changed. In apps/maple-web, `npm audit --offline --ignore-scripts` returned

```text
found 0 vulnerabilities
```

Offline results provide limited advisory coverage. Python audit tooling was unavailable. The local sign-off covers the code changes only. A current dependency audit remains outstanding for release.

```text
/tmp/maple48/labenv/bin/python: No module named pip_audit
```
