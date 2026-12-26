# PR 32 · Align main with guardrails and graph workflows

Class L · 2026-12-26 · Release Manager

The owner requested full local and remote alignment and merging all remaining branches, including the two pending README edits and language badges. At intake every branch except feat/guardrails-graph was already contained in 7783d26. Preserve ancestry with a fast-forward after green CI on the final head. Stop on a changed base or head.

| Member | Decision | Record |
|---|---|---|
| Code Reviewer | Approve | [Review](../reviews/align-graph.md) |
| Security Reviewer | Sign off | [Security](../qa/align-graph-security.md) |
| QA Engineer | Pass | [Verification](../qa/align-graph.md) |
| Project Reviewer | Sign off | [Scope](../reviews/align-graph-scope.md) |
| Compliance Officer | Sign off | [Compliance](../qa/align-graph-compliance.md) |

Unanimous for public source merge. No open major findings, blockers, vetoes or waivers. The implementation reviewed at d890ea4 is unchanged through 3811dc6. The latter includes the README edits and closes the minor Designer recovery documentation finding. The council records themselves add documentation only.

Local regression on 6d608ee used a clean archive, disposable PostgreSQL and loopback NATS. Seven skips cover optional Protobuf and broker conditions.

```text
5027 passed, 7 skipped, 5 subtests passed in 340.95s (0:05:40)
Success: no issues found in 219 source files
```

Verify every tip against main after integration. Roll back through a reviewed revert of the integrated changes if needed. No release, deployment or production data approval.

## Windows follow-up

[Windows CI](https://github.com/maheshvaikri-code/maple-oss/actions/runs/51958875588/job/160647986909) exposed a POSIX-only ledger assumption. All five members above independently passed the test-only correction at cbd6ab0. It verifies refusal and absence of a file on unsupported platforms and retains the POSIX assertions. Require native Windows and all other hosted checks on the final head.
