# G5 security review · Studio pilot

Security Reviewer · `56e6015f..32b0a88d` · [brief](../briefs/studio-pilot.md), [plan](../plans/studio-pilot.md) and [ADR 256](../adr/256-studio-pilot.md).

**Decision — local review passes. Release sign-off remains pending hosted audits.** No critical, high, medium or low security findings in this change. Manifests and locks are unchanged. The hosted Security Scan must provide Web advisory and Python pip-audit results and disposition any findings before release. Offline dependency consistency alone cannot establish advisory status.

The assets are the lab keys, proposal integrity and private decision evidence. The browser receives author-controlled definitions and talks to separate role endpoints. The main risks are exposing keys, presenting misleading decision state and repeating execution after an uncertain write.

- Queue and detail values use text nodes and a closed status palette. Filtering stays local. Server checks for role, scope, policy, key and pending state remain intact. Unresolved records offer no write controls. A lost decision response leaves the key cleared and actions disabled.
- The harness starts a trusted lab with an argument array, keeps launch data in a pipe and uses separate browser contexts. The rehearsal checks write order, final storage, observed request origins and receipt contents and permissions. Cleanup targets its own temporary directory. Both committed screenshots show synthetic queue data without keys.
- The operator sees all launch credentials. This rehearsal assumes a trusted local account and cannot demonstrate independent custody or production isolation.

## Local evidence

Selected output from the candidate checkout. Pytest also emitted the existing pytest-asyncio fixture loop scope deprecation warning.

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 56e6015f)"
Secret scan clean across 5 commit(s).
$ python -m pip check
No broken requirements found.
$ python -m pytest -q -o addopts= tests/test_studio_{submissions,receipts,pilot}.py
....................                                                     [100%]
20 passed in 0.13s
$ node apps/maple-web/tests/studio-pilot.mjs --ui
queue light minimum badge contrast 5.77
queue dark minimum badge contrast 6.39
Pilot keyboard filter passed.
Pilot focus return passed.
Pilot failed and empty reads passed.
unresolved light minimum badge contrast 6.33
unresolved dark minimum badge contrast 8.57
Studio pilot passed: 2 roles, 3 decisions, 1 offline execution, 3 private receipts, no replay.
~~~
