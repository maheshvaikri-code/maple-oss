# G5 security review of production recovery evidence

**Signed off for local verification.** No blocking finding in the inventory change and the production evidence and recovery tests reviewed against the [plan](../plans/production-evidence.md) at base `2efcdb0c`.

The operator check precedes discovery. The inventory runs read-only in a repeatable snapshot, with a fixed search path and filtered row visibility rejected. Each new workspace predicate binds the validated workspace. The SQL template uses fixed internal fragments. Only counts and digests leave the inventory. The trigger check rejects missing or disabled admission for enrolled workspaces, and partial table installations stop capture. The change grants no database privilege. The recovery fixture uses fixed local login names and an isolated cluster.

Keep the source fenced and obtain a fresh, independently retained pin from a trusted source after upgrading. Matching evidence does not certify database ownership, PostgreSQL privileges, host configuration or the trustworthiness of the source. Verify those separately before resuming workers.

## Local checks

Ran `python -B -m pytest -p no:cacheprovider -o addopts= -q -rs tests/test_production_evidence.py` with the lab environment and private PostgreSQL. pytest-asyncio warned about its future fixture loop scope default.

```text
...                                                                      [100%]
3 passed in 2.25s
```

Scanned the three reviewed files and their local history outside remote refs for private keys, token formats, literal secrets and credential URLs. Ran `pip check` and matched installed versions against the cached December 31 pip-audit report. No dependency change. Refresh advisories before release. No remote audit was performed.

```text
No broken requirements found.
audit rows 72 matching installed versions 72 matched advisories 0
credential pattern matches 0
local history matches 0
```
