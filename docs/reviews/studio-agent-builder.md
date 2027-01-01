# G4 review of Studio agent builder

Code Reviewer · 2026-12-31 · 8f4063ab..a84cfb18

Reviewed the [brief](../briefs/studio-builder.md), [plan](../plans/studio-builder.md) and [ADR 274](../adr/274-studio-builder.md).

## Findings

| Severity | Location | Finding and remedy | Status |
| --- | --- | --- | --- |
| Major | tools/studio/agent-fleet.js, builderFields | Preview becomes the first submit button. Enter in Managed name silently fails with zero cases and spends shared work units with sample cases. Restore create/save as the default submitter, make preview explicit and cover both keyboard paths. | Fixed in c1edcecb |
| Nit | docs/plans/studio-builder.md line 9 | Remove trailing space. | Fixed in c1edcecb |

## Evidence

Ran `python -m pytest -q tests/test_studio_builder*` and the Chrome test `node tests/studio-agent-builder.mjs` from apps/maple-web. Inspected light and dark screenshots at 1280, 1440, mobile and 200% zoom.

```text
============================== 39 passed in 5.48s ==============================
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
```

Before correction, a separate Chrome check using the same fixture and request listener. Enter a valid Managed name, press Enter, load sample cases and press Enter in the name field again. Recorded fleet operations and checked the diff with git diff --check.

```text
zero cases []
sample cases [ 'preview' ]
docs/plans/studio-builder.md:9: trailing whitespace.
```

## Scope and verdict

Local scope preserved. Reviewed runtime limits, per-case history isolation, saved suite invalidation, release checks, aggregate accounting, reviewer redaction and dirty editor handling. G4 passes after review of c1edcecb. The preview button now explicitly invokes the same validated submission path. Chrome confirmed that Enter sends create and returns HTTP 200 both without cases and with sample cases. Inspected fresh responsive captures. The changelog has a working-tree update. No open findings.

Reran `node tests/studio-agent-builder.mjs` at c1edcecb. The command `git diff --check 8f4063ab..c1edcecb` produced no diagnostics.

```text
Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile
```
