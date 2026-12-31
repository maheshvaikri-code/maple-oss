# MAPLE Web Network consolidation

Local qualification of 83d98e8c and documentation review through 9f6b0e38. The [plan](../plans/web-network-consolidation.md) supersedes earlier assumptions about separate formats in the [original lab qualification](web-network-lab.md). Independent code review found one leftover migration guide label, corrected with this report. Independent QA and security reviews cleared the change. No dependency or permission changes.

The Chrome test passes a normalized graph through IndexedDB and back to direct execution. It compares the output and step count, holds a run before an oversized wave and holds another after consuming two persisted steps. Skipped nodes consume no steps. Both parsers' entry points reject version selectors. The first draft of the test redeclared a counter. Renaming that local variable resolved the syntax error.

Selected local output from npm test, workflow parity, Python migration and gate tests, Chrome continuity, Studio, signed networks and web_qualification.py in that order follows.

```text
ℹ tests 111
ℹ pass 111
ℹ fail 0
ℹ skipped 0
ℹ tests 3
ℹ pass 3
56 passed in 0.46s
Continuity Chrome PASS · offline restore, claim races, hooks, limits, branches, sync retries, isolation and corrupt state
Mesh Chrome passed · offline resume, lost reply, independent approval, rollback, replay, branch, export and layouts
Signed desk passed: three agents, review, keyboard, cancellation, redacted Observe export, clear, 320px, local-only.
148 passed, 101 subtests passed in 8.20s
```

TypeScript built and npm pack produced a private archive. Black and targeted Flake8 checks passed. An exploratory mypy run with imports skipped lost relay type information. With repository import settings, mypy reported `Success: no issues found in 2 source files`. The local link check resolved 31 network links before the migration guide correction. Reviewed the Studio light desktop capture. Firefox remains unqualified. Qwen was disabled. No live partners, remote runs, background services or publication.
