# Project Reviewer · source merge · 2026-12-26

**PASS** for 7783d26..50bd68c under the enterprise profile. No scope blocker. Also reviewed the two-line Designer recovery clarification in 3811dc6. It correctly separates local replay from durable qualification. This vote covers merging source and documentation into the public repository. The earlier [qualification](../releases/graph-qualification-candidate.md) and [operations](../releases/enterprise-operations-candidate.md) decisions granted no public push authority. Record the owner’s separate public merge instruction in the council verdict. The runtime qualification remains limited to opt-in local synthetic use. Package publication, release promotion, production data and deployment remain outside this vote.

| Brief | Acceptance evidence reviewed |
|---|---|
| [Foundation](../briefs/guardrails-foundation.md) | [Evaluator QA](../qa/guardrails-foundation.md) records 40 focused policy cases and the invoice example. [Review](guardrails-foundation.md) closes boolean versus integer comparison. Strict versioned JSON, binding, denial precedence, missing facts and budget cases are in tests/autonomy/test_stage_policy.py. |
| [Local execution](../briefs/local-guardrails.md) | [Independent QA](../qa/local-guardrails-independent.md) covers blocked dispatch, typed graph validation, branching, invoice review and recovery. Amended parent input now stops stale child approval. [Regression](../qa/local-guardrails.md) records the corrected run. |
| [Distributed execution](../briefs/distributed-guardrails.md) | [Independent database checks](../qa/distributed-guardrails-independent.md) and [restart trial](../qa/distributed-guardrails.md) cover registered identities, joined routes, revocation, expiry, approval contention, policy and branch failure, and reconciliation after a crash. [Reviewer lock veto closed](distributed-guardrails-security.md). |
| [Integrations](../briefs/guardrail-integrations.md) | [Independent QA](../qa/guardrail-integrations-independent.md) covers faulted and missing edges, cross-worker charge deduplication, private data checks and Connect dispatch controls. |
| [Designer](../briefs/graph-designer.md) | [Browser QA](../qa/graph-designer-independent.md) covers typed editing, policies, compiler validation, version comparison, pinned replay and read-only audit. Touch used emulation. |
| [Qualification](../briefs/graph-qualification.md) | [Independent rehearsal](../qa/graph-qualification-independent.md) recovered the old receipt after repeat installation, preserved guarded history, verified one dispatch across processes and exercised 320 px keyboard access. [Wheel and regression](../qa/graph-qualification.md) include PostgreSQL, NATS and installed browser assets. [Compliance boundary](graph-qualification-compliance.md) remains synthetic. |
| [Enterprise operations](../briefs/enterprise-operations.md) | [Independent checks](../qa/enterprise-operations-independent.md) map criteria 1–8 to correlation, error classification, quota contention and faults, bounded telemetry, drain, budgets, incident lookup and HTTP tests. [Final regression](../qa/enterprise-operations.md) covers tenant isolation and four PostgreSQL clients. Live exporter, remote trials and soak remain open. |

The seven additions are recorded under Unreleased. Package metadata adds Designer assets only. The engineering controls inventory records exposure and promotion gaps. The requested logo and badge changes link to repository implementations. Python versions reflect the CI matrix. No dependency or version change was found.

Independent documentation checks on the unchanged README and the candidate's added relative links produced the following output. The range passed git diff --check without output.

```text
README has all 5 required sections
Local targets 17 missing []
```

Recorded output from the operations QA report for 965a1e8 follows. I verified that changes through 50bd68c after that revision are documentation only. I did not rerun this suite. The seven skips cover optional Protobuf and broker conditions.

```text
5027 passed, 7 skipped, 5 subtests passed in 328.11s (0:05:28)
```

## Public source merge reassessment · b86260f..cbd6ab0

**PASS** at `cbd6ab0`. Only tests/operations/test_operations_console.py changed. The operations brief still covers incident lookup and redaction on every platform. The test preserves all POSIX publishing assertions and verifies the existing refusal in maple/observe/ledger.py lines 29–31 and absence of a ledger file on other platforms. No product behavior or supported platform claim changed.

Independent macOS run with the repository Python 3.12 environment produced the following result. Native Windows remains outside this local check.

```text
$ ../maple-oss/.venv/bin/python -m pytest -q -o addopts= -p no:cacheprovider tests/operations/test_operations_console.py
5 passed in 0.05s
```
