# Phase 43 · Workflow benchmarks to main

Release Manager · 28 December 2026 · Class L · 0c6bb307..91a109c5. Only verification and review reports follow. Owner authorization covers source integration after hosted checks.

| Member | Decision |
| --- | --- |
| Code Reviewer | [Passed](../reviews/workflow-benchmarks.md) |
| Security Reviewer | [Local review passed subject to hosted audits](../qa/workflow-benchmarks-security.md) |
| QA Engineer | [Passed](../qa/workflow-benchmarks-independent.md) |
| Project Reviewer | [Scope approved](../reviews/workflow-benchmarks-scope.md) |

Unanimous conditional source approval. Require [full regression evidence](../qa/workflow-benchmarks.md), green hosted checks including dependency audits, unchanged base and reviewed head. Compare resulting trees after squash. Synthetic fixtures only. No personal data, risk exceptions or vetoes. Two local server diagnostics limit interpretation of recovery results. No production or release authority. Revert the benchmark modules, tests and durable job addition together to withdraw.

All four reviewers rechecked the private gateway deadline correction at acc444d7. Their attached decisions remain unanimous, conditional on final hosted verification. This supersedes the earlier source cutoff. The complete local regression passed again.
