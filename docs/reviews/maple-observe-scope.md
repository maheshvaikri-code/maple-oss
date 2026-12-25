# MAPLE Observe scope review · 24 December 2026

**Project Reviewer · Class L · Conditional G6 entry for local preview.** The seven [brief criteria](../briefs/maple-observe.md) have local evidence at `eb32522..0b05a9d`. The integration owner must record the full regression result and resolve any failures before entry. No external release or production qualification is authorized.

## Acceptance evidence

1. **Correlation and privacy.** The contract tests check the closed v1 mapping. [QA](../qa/maple-observe.md) exercised Bot hit and miss recording and a scripted agent via Core. The integration tests inspect stored observations for content. The trace below joined four event kinds. Bot requires explicit flags and Core requires subscription.
2. **Accounting.** My independent model reports sum to 73,560,000 nanoUSD, matching QA's calculation with four token categories. Pricing and usage coverage tests distinguish unknowns from free usage. Each report covers one tenant. Core run totals can omit provider usage, so differentiated prices require explicit call records.
3. **Scoring and gates.** Adapter tests exercise binary agent and tool outcomes, normalized retrieval scores and workflow order, status, retries and state checks. QA recorded budget, error and latency breaches. [G4](maple-observe.md) verified that sparse measurements no longer satisfy sample requirements.
4. **Batch integrity.** The transport tests exercise conflicting and repeated deliveries across reopen. QA recorded four distinct inserts with 16 concurrent clients, zero additions on signed replay and rejection of a mismatched tenant. [Security](../qa/maple-observe-security.md) confirmed the trusted local storage and key assumptions.
5. **Scheduled checks.** My two checks used consecutive equal windows with six scores each. A 1,300 basis point drop breached a 1,299 limit and passed at equality.
6. **Reports.** QA inspected HTML and JSON and counted 21 unlabeled Prometheus series. I checked per-model costs, latency and trace membership. Visual and assistive technology qualification remains outside this evidence.
7. **Operations.** QA exercised the 100,000-row ceiling, overflow, replay, snapshot reopening and retention. G4 and QA verified rejection of truncated restores. Security checked private paths and lock contention. The [operator guide](../observe.md) covers restore isolation, reapplying retention, replay and rollback.

## Independent CLI evidence

I ran `.venv/bin/maple-observe` with a temporary private database and tenant `demo`. Selected output shows demo JSON, model name/count/cost in nanoUSD/p95 in ms, then threshold/verified exit/alerts/previous and current scores, and finally the ordered kinds for `trace demo-1`. Checks used `--kind eval --start-ms 2000 --end-ms 3000 --baseline --min-count 6` with each quality drop limit.

```text
{"added": 48}
atlas 6 39630000 360
cedar 6 33930000 330
1299 1 ['quality_drop'] 9800 8500
1300 0 [] 9800 8500
['eval', 'model', 'tool', 'workflow']
```

## Scope and completion

The [plan](../plans/maple-observe.md), [ADR 190](../adr/190-observe.md), Bot guide and unreleased changelog match the local implementation. No extra service, dependency, provider pricing feed or protocol change entered the diff. No outstanding major review findings or waivers. The review records landed at `2c006a7`. Both `git diff --check eb32522..0b05a9d` and `git status --short` at that documentation commit produced no output before this report.

QA recorded 104 targeted passes on the corrected build. The integration owner separately reported 152 Observe and Bot passes on each of Python 3.10, 3.11 and 3.12 and clean Black, isort, flake8 and strict mypy with silent imports on 17 files. Those runs overlap. Python 3.8 runtime support is unverified here. The owner must also commit final records and verify a clean tree at handoff.
