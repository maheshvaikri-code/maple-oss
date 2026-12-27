# Enterprise merge council · Project Reviewer · 27 December 2026

**PASS for source integration into main** from `655a67fc75959a06dc14517431899bcacefc4e80` through `50ec8d7471037e7fd875069ec32d60fdb0647c2b`. No open scope blocker or waiver identified. This vote covers the requested consolidation of outstanding branches, including their tests, workflows, documentation and design guidance.

## Branch coverage

Local main and origin/main both resolved to the base. The outstanding local refs comprised 22 feature branches and the integration branch. The latter and feat/studio-agent-lifecycle both pointed to the candidate. All available local and remote-tracking tips are reachable from it. These checks used the local ref snapshot without fetching.

~~~text
$ git rev-list --left-right --count 655a67f...50ec8d7
0	255
$ git for-each-ref --no-merged=50ec8d7 refs/heads refs/remotes | wc -l
       0
$ git diff --shortstat 655a67f..50ec8d7
 517 files changed, 45700 insertions(+), 1066 deletions(-)
$ git diff --check 655a67f..50ec8d7; echo $?
0
~~~

## Acceptance and limits

I matched all 22 changed briefs by filename to their plans, G4 reviews, scope decisions, QA, independent checks, security reports and release records. None of those records was missing. README and the Unreleased changelog describe the changes.

- Phases 1–8 cover engineering checks, identity, request validation, supply chain, persistence, runtime, capacity and recovery. The [Phase 4 closure](../releases/supply-chain.md) supersedes the pending local decision. The [capacity review](capacity-scope.md) records approval for the two optional public settings.
- Phases 9–16 cover governance, operator controls, Studio and identity. The [authority review](control-plane-scope.md) retains the private interface boundary. The [Studio review](management-studio-scope.md) and [directory recovery review](studio-resilience-scope.md) limit qualification to controlled environments.
- Phases 17–22 cover monitoring, delivery, orchestration, scheduling and resident workers. The [lifecycle evidence](../qa/studio-lifecycle.md) records 6,148 passing tests, seven skips and five passing subtests at 869b69a. I checked that only eight evidence and handoff documents changed afterward. I did not rerun tests. The [site exercise](../qa/studio-lifecycle-site.md) cannot establish physical failover of this exact revision.

Release requires a tag trigger and publishing requires a published release or manual dispatch. Merging main alone invokes neither workflow. Retain the private synthetic qualification limits. This vote grants no tag, package publication, deployment, site access or database promotion. Require the filed unanimous council verdict, including compliance for identity data, and successful required checks on the final integration head before merging.

## Incremental scope vote · 50ec8d7..0fae8e0

**PASS through 0fae8e0 for the same source merge.** The owner approved “Yes, verify Windows refusal and retain full POSIX coverage”. Two runtime guards reject non-POSIX private storage and resident startup before file inspection or worker setup. Five plan edits replace a checkout-specific path with `$REPO_ROOT`. No workflow or public interface changed.

I compared test functions by file and name in the six changed modules using Python ASTs. The output gives original count, revised count, removals and unchanged function trees.

~~~text
38 42 0 27
~~~

I checked the other eleven original functions against the diff. Their POSIX assertions remain intact. Windows paths check refusal, including unchanged existing queue and ledger bytes, absent new files and no worker launch. All 14 original dispatch tests retain identical function trees under the POSIX branch. `git diff --check 50ec8d7..0fae8e0` exited 0. This is a scope review only. Native Windows and POSIX execution remain subject to QA and required CI checks.

## PR 33 follow-up · c718c50..97c3ed8

**PASS through 97c3ed8 for source integration.** The six files between the prior vote and c718c50 contain council records only. I compared the next four commits with the [hosted failures](../merges/enterprise-22.md) and found no scope expansion.

- SCIM accepts an absent query on four listing routes. Supplied queries retain strict parsing and the three-field limit.
- CI provisions PostgreSQL 17 and the existing durable extra on Linux and macOS jobs using Python 3.11 or newer. The matrix, exclusions and pytest invocation remain unchanged.
- The approvals and failover tests retain the POSIX assertions. Windows checks refusal before storage or fencing and separately verifies that mismatched receipts prevent promotion.
- Partial body reads use the remaining [ingress budget](../briefs/resilience.md). The added test covers shutdown that interrupts only the writer. The original interruption case and timeout remain in place.

`git diff --check c718c50..97c3ed8` exited 0. I reviewed the recorded archive result of 6,153 passes, seven skips and five passing subtests. I did not rerun tests. Hosted verification on the final head, including native Windows, remains required.
