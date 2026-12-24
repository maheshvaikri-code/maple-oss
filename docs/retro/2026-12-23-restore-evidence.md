# Restore evidence retrospective · December 23

G0–G7 covered the local increment in the [brief](../briefs/restore-evidence.md).
The installed cold restore exposed the limits of counts. Both the old and
new snapshots contained the same number of grants and mail records.
Comparing their content revealed both changes.

Code review found one defect before handoff. Mixed help arguments exited
successfully because argparse ran its help action before validating the
remaining arguments. The CLI enabled help unconditionally. The workspace
grammar admits leading hyphens and initial tests used ordinary names.
The contract tests now include mixed flags and literal option-shaped names.
For future operator commands, include parser exit paths and output shape
in the initial acceptance matrix. Keep the new cases in test_evidence.py.

A matching stale reference still cannot establish freshness. Preserve
independent receipt and identity evidence as the next recovery priority.
