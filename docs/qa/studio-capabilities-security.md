# G5 security review for Studio capabilities

**Signed off for 00bf9f0..5a6e408** against [the brief](../briefs/studio-capabilities.md). No blocking security findings.

- The public asset contains fixed catalog text and local view names. Session data stays in the authenticated snapshot. Directory rendering returns before workspace navigation. Fleet links require the existing control flag. No privileged handler, remote target or authorization logic changed.
- Search uses literal matching with a 128-character field limit. Filters stay in page memory. Snapshot values are escaped in generated markup or assigned via textContent. Assigned-run actions use numeric snapshot positions. No new logging, executable input or persistent storage.
- Local pattern scans found zero key/token matches in tracked Studio files and zero credential matches on added lines in the range, individual commits and tracked working diff. No manifest or lockfile changes.

Local evidence from the reviewed Studio files

```text
$ .venv/bin/python -m pytest -q tests/test_management_studio.py
============================== 11 passed in 4.50s ==============================
$ cd apps/maple-web && npm audit --offline
found 0 vulnerabilities
```

The offline audit cannot verify current registry advisories. Browser verification belongs to the separate QA report.

## Follow-up for 5a6e408..cb72cf5

**Medium · correction requested before sign-off.** In `tools/studio/studio.js` lines 762, 936 and 1214–1222, Offboard buttons inherit a positional focus key. Removing the label comparison allows focus to move to the next identity in the same slot after offboarding. A second Enter can remove that identity's grants from the draft. Publication still requires review. Preserve the label check or key each Offboard button by subject and verify focus after removal.

The new agent and run keys are HTML-escaped and compared as strings. Neither dispatch nor authorization consumes these keys. Both changed modules passed Node syntax checks and the added-line credential scan returned `0`. This was a static review of the regression.

## Follow-up for 1b3cdaa

**Resolved · G5 security signed off.** Offboard now uses the escaped subject as its focus key. Focus restoration also checks the label. Both removal paths focus the persistent, focusable main element before rendering, so a second Enter cannot activate the next row. The regression test asserts focus on main and verifies both remaining identities after a second Enter. Reviewed the test statically. Node syntax checks and `git diff --check cb72cf5..1b3cdaa` passed. The added-line credential scan returned `0`.
