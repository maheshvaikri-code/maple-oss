# G4 review of the README refresh

Code Reviewer · 2026-12-29 · `6c9774e4..3dd6407a`

Reviewed the [brief](../briefs/readme-refresh.md), [plan](../plans/readme-refresh.md) and [ADR 258](../adr/258-readme-refresh.md). The diff covers the root, eight companion guides, the runtime guide, brand images, changelog and planning records. No runtime or packaging changes. The root retains the requested headings, category comparison, language links and attribution. The guides distinguish local fixtures from deployment evidence and describe the missing n8n client.

## Findings

No blockers or major findings. One minor issue in [the calculator recipe](../runtime-guide.md#autonomous-agent-with-a-safe-local-tool), line 592 at the reviewed revision. The moved example uses `isinstance(node.value, int)`, which accepts booleans. Evaluating `print(calculate('True + 2').unwrap())` with the helper extracted from the recipe printed

```text
{'result': 3}
```

**Resolved in `d76dfce5`.** Re-extracted the helper and ran its four assertions, including the 128 and 129 character boundaries. Repeated `True + 2` and checked `2 * 3` with the revised recipe.

```text
{'errorType': 'VALIDATION_ERROR', 'message': 'operands must be integers'}
{'result': 6}
```

## Evidence

`git diff --check 6c9774e4..3dd6407a` exited cleanly. A local Python scan compared Markdown link destinations and image sources against the Git tree, checking heading fragments in the target files. It included references from unchanged Markdown into the changed files.

```text
602 local targets, 127 heading references, 47 from unchanged documents
unresolved: []
```

Ran the root Python block, `python -B -m maple.cli doctor --json`, and `python -B -m maple.connect inventory` piped into a JSON array count. Ran `python -m pytest -q -p no:cacheprovider tests/adapters/test_crewai_adapter.py`. Selected output follows.

```text
worker Hello, MAPLE!
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
195
============================== 3 passed in 2.90s ===============================
```

The harness matched all five expected cases. Ran the offline Core recipes from secure links through artifact storage with a temporary process-only secret. Output follows.

```text
{'phase': 'active'}
worker-agent
https://example.test/doc-42
session.message.accepted
sha256:4a9d8f9eb2c7ee7560183ce3b451598ed2ce7c50cbeceb42cefa936c97974feb 24
```

External links, live services, publication and the full test matrix were outside this focused review.

## Decision

**Pass G4.** The minor finding is closed. Hand off to G5.
