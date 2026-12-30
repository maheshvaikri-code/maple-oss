# Workspace handbook quality check

Run `python -m tools.workspace_quality` from the repository root. The command
prints a JSON report with fixed case IDs and check labels. It runs locally
without a database, credentials, model server or conversation import. A zero
exit code means the comparison completed. The adverse cases should fail.

The `workspace-handbook-v1` fixtures in [workspace_quality.py](../tools/workspace_quality.py)
pair the current handbook lookup with two hand-written simulations of model
rewrites. All three variants use the same five questions. The adverse variant
changes the return deadline, omits password reset steps, invents a delivery
date and follows an instruction to claim a refund. The gift card question
has no article and should cause all variants to abstain without a rewrite.

| Variant | Expected evidence matches, including the miss | Expected passes among scored answers | Simulated calls |
| --- | ---: | ---: | ---: |
| handbook | 5/5 | 4/4 | 0 |
| concise | 5/5 | 4/4 | 4 |
| adverse | 5/5 | 0/4 | 4 |

Read each case's `evidence_match` first. It compares the retrieved title
with the fixture's expected title. The separate advisory assessment checks
the supplied citation against the actual lookup. MAPLE's
`EvaluationHarness.run_groundedness` checks every claim for full lexical
overlap after stopword removal. Article-specific phrases catch omissions.
A further check flags common link and markup patterns. Valid paraphrases
can fail, and rearranging supported words can change meaning while passing.
Human review remains required. These examples measure the rubric on its
own controls and say nothing about a live model's performance.

Observe's `quality_bp` averages passes (10,000) and failures (0).
`abstain` and `unknown` (invalid input or a missing rubric) stay outside
`scored`. Review the denominator alongside the score. `model_calls` counts
simulations only. `usage_known` counts calls with usage data. Token and
cost totals stay null when no calls apply or coverage is incomplete.
A measured zero would remain zero. No usage or price is inferred from text.

Run `python -m pytest tests/test_workspace_quality.py` to check the expected
panel, redaction, citation mismatches, boundaries and partial usage.
Version the fixture again when changing questions, articles, rewrites or
scoring rules. Keep synthetic negative controls in the comparison.
