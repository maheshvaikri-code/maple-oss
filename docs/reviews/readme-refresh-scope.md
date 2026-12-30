# README refresh scope review

**Scope approved for `6c9774e4..d76dfce5`.** G6 entry remains conditional on G4 approval, final G5 security coverage of the calculator revision, closure of any blocking findings and a clean committed handoff. No external release is authorized.

The [brief](../briefs/readme-refresh.md), [plan](../plans/readme-refresh.md) and [ADR 258](../adr/258-readme-refresh.md) agree on the sequence. Commit `facf0047` introduced the root and runtime guide before the application, companion and launch changes in `62d0bcdc`, `1429504a` and `3dd6407a`.

1. The root retains both local logo references, the language links, the category comparison and author credit. Both PNGs are tracked. I ran the first Python block from the reviewed tree in the local virtual environment. It printed `worker Hello, MAPLE!`.
2. The root distinguishes the 2.2.0 baseline from the checkout, compares runtime choices and links Phase 45 results and outstanding deployment gates. The eight planned headings remain. The runtime guide carries the detailed recipes. The sole change after independent QA tightens the calculator example. Running lines 577–608 of that guide at `d76dfce5` with `.venv/bin/python -B` completed all four assertions, including the 128 and 129 character cases.
3. All nine tracked public README files changed. The eight companions cover Launch, Bot, Web, examples, demo, demo package and both n8n guides. [Independent QA](../qa/readme-refresh-independent.md) records each local first action, link and anchor checks, 29 rendered diagrams and 72 passing focused tests. The [security review](../qa/readme-refresh-security.md) records trust boundaries for the original guide set.

The changed paths are Markdown and two brand PNGs. The Unreleased changelog records the new navigation. No runtime, dependency, site or internal manual changed. No scope exceptions identified.

Local evidence from the reviewed range

```text
$ git diff --name-only 6c9774e4..d76dfce5 | grep -E '(^|/)README.*md$'
LAUNCH/README.md
README.md
apps/maple-bot/README.md
apps/maple-web/README.md
demo/README.md
demo_package/README.md
examples/README.md
n8n-integration/README.md
n8n-integration/docs/README-DETAILED.md
$ git diff --check 6c9774e4..d76dfce5 && echo 'whitespace clean'
whitespace clean
```
