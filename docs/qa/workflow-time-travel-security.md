# Workflow Time Travel security review

**G5 decision at 347aa81f — return to G3.** One medium evidence-integrity issue in the change from b32fb75f. No observed cross-tenant disclosure or execution of imported evidence.

## M1 · Invalid single-step fan-out passes export and import

In `maple/timetravel/_history.py`, `_validate` limits cumulative nodes to 65 times the step count. `_transition` checks the old prefix and source but leaves the rest of the new step unchecked. A short first step makes an impossible second step fit. Native Workflow allows one source and up to 64 distinct branch nodes, excluding the source. This affects the credibility of imported evidence even when the sender is trusted. Enforce the per-step limit and distinct additions, including the source, on both paths. Preserve repeated visits across steps. Test at the limit, above it and with a duplicate.

Local synthetic reproduction at the reviewed revision

```python
from tests.test_timeline_history import _history, _FIELDS
from maple.timetravel._history import parse, sanitize
h = _history()
h[2]["completed_nodes"].extend("node"+str(i) for i in range(66))
print("Native export accepted additional nodes:", len(parse("east", sanitize("east", "batch", h, _FIELDS), _FIELDS)["frames"][2]["completed_nodes"]) - len(h[1]["completed_nodes"]))
```

```text
Native export accepted additional nodes: 67
```

## Trust boundaries

- The trusted host assigns identity, tenant, roles, workflow factories and model allowlists. Registered Python has host privileges. The simulation restriction depends on host review. No arbitrary code loader or new external endpoint appeared in the diff.
- Tenant-scoped queries bind values. Branch reservations recheck parent activity and digest under the write lock. Archived reads require the archivist role. The database owner remains trusted. Full history and audit lists grow with the tenant and require a bounded lab dataset.
- Imports use bounded canonical JSON with scalar field projection. Source authentication and value disclosure review remain exporter responsibilities. Imported records are refused before dispatch.
- The TLS fixture uses short-lived credentials, private files and loopback. Subprocess code is fixed and arguments are separate. No live inference or external service was used in this review.

## Checks

`python -m pytest -q -p no:cacheprovider -o addopts= tests/test_timeline_*.py tests/test_workflow_timeline.py` (summary)

```text
78 passed in 7.25s
```

`python tools/check_secrets.py --base "$(git rev-parse b32fb75f)"` and the same detector on the uncommitted diff

```text
Secret scan clean across 4 commit(s).
uncommitted diff credential match: False
```

Manifest and lock comparison plus `python -m pip check`

```text
No dependency manifest or lock changes
No broken requirements found.
```

The local dependency consistency check does not assess known vulnerabilities. No advisory scan was possible with the available offline tools. Keep the advisory audit open for release.

```text
/tmp/maple48/labenv/bin/python: No module named pip_audit
```

## G5 recheck at 563d387c

**M1 resolved. Security sign-off for the reviewed code in the synthetic lab.** The parent reviewer owns the separate dependency advisory audit. This review grants no release authorization.

Reviewed `347aa81f..563d387c`. Each transition now validates the number and uniqueness of newly completed nodes. Parallel commits require a distinct pending join. I repeated the 67-node case against the exporter and a separately resealed import. Both rejected it. The regression tests also accept 64 branches plus their source. Routing attribution survives unchanged steps in native evidence and is excluded from the exported projection. No new execution path for imports appeared.

Rechecked the original targeted suite, scanned outgoing history from b32fb75f and checked the working diff and untracked review files. Selected output follows.

```text
Secret scan clean across 7 commit(s).
sanitize Inconsistent committed step
parse Inconsistent committed step
uncommitted credential match: False
86 passed in 8.08s
```
