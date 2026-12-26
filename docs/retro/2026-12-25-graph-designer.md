# Graph Designer retrospective · 2026-12-25

The private [Phase 7 brief](../briefs/graph-designer.md) is met for local use. The [qualification record](../qa/graph-designer.md) maps implementation history to test output and independent findings. The [candidate checklist](../releases/graph-designer-candidate.md) separates local acceptance from publication.

## What worked

Freezing the document, transport and canvas contracts allowed separate implementation and independent review. A packaged browser test exercised both the static file allowlist and the distribution metadata. Running an additional CLI restart trial checked that history survives while sessions expire.

## What changed after review

- The initial walkthrough saved before opening the auditor, hiding the empty workspace state. The regression now starts that role first and loads the first saved version in the same session.
- Removing a schema field caused a select control to default to an empty value, which meant unconditional enforcement. Missing references now remain visible and require a deliberate correction. Keep cross-form edits in the browser regression suite.
- Layout used a separate badge for each route. Equal destinations placed labels at identical coordinates. The canvas groups outcomes per destination, with a dedicated layout test.

## Follow-up

The full Python run started before the last browser changes. Preserve fast focused retests during development and freeze a single revision for all release checks. Include manual screen reader testing, a fresh advisory audit and an operator rollback drill in enterprise qualification. No doctrine change proposed.
