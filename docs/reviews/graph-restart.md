# Worker recovery review

G4 code review and G5 security and QA independently accepted the parent-liveness change. QA exercised the poll loop with simulated parent loss before and during polling and during a transition. Security found no new privilege or dependency. Existing dependency reports were checked locally. A fresh online audit was outside the exercise.

## Persistent synthetic execution

G4 independently reviewed the execution and control paths. Code review recommended explicit proof that retirement survives restart. G5 QA ran a separate probe that refused redefinition of a retired plan with VERSION_CONFLICT. The independent QA suite reported 14 passes. Security accepted the local trusted-owner boundary and called out the need to constrain SSH arguments and diagnostics in the private driver. The test harness accepts trusted command vectors only. Use private operator logs and avoid credentials in arguments. The test driver inherits stderr for cgroup admission evidence.

Added subsequent coverage for a wrong plan fingerprint across two refused starts, changed recipe refusal, a replay of the exact suite and three complete Studio processes. A static check flagged a hardcoded socket parent. TemporaryDirectory now chooses a private system temporary directory. Rerun the checks in the [QA report](../qa/graph-restart.md) before any use outside the lab.
