# Phase 8 retrospective · 2026-12-25

All four [acceptance criteria](../briefs/graph-qualification.md) have local evidence in the [qualification record](../qa/graph-qualification.md). Independent reviews support the [private trial decision](../releases/graph-qualification-candidate.md).

## Keep

Running the previous and candidate clients as separate processes made import paths observable. Comparing the original receipt and the whole visible guarded status checked both sides of the rollback. A synchronized worker start exercised competition for one grant. The original unopposed resume test remains in the matrix.

## Corrected during verification

The standalone probe initially lacked type annotations. Focused mypy caught issues outside the package checks. The first installed-test directory excluded the repository examples used by crash tests. All six failures were missing example imports. Restoring the test fixtures and configuration while excluding the maple source tree allowed all 251 selected tests to run against the wheel.

## Follow-through

Future release lanes should stage examples and test configuration separately from the installed library, type-check standalone probes and assert the imported package path. Keep private trial artifacts under the same retention policy as their source records. No doctrine change proposed.
