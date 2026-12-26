# G5 security review · recovery assurance

**Local sign-off for 956fe5c..9cf790c.** No blocking security findings for the [synthetic lab](../briefs/assurance.md) under the [planned controls](../plans/assurance.md). Live qualification and the full regression run belong to central QA.

- The aggregate takes no database target, evidence file or promotion request. Private temporary directories contain local sockets, synthetic receipts and retained backups. Trust the checkout, executable search path and local OS account. The fixed Git baseline contains zero symlinks under maple. Commands use argument arrays or a fixed shell driver. The rolling child checks source paths and uses a restricted environment. SQL added by the rolling lab uses literal role names.
- Restore checks paths and file content twice, refuses special entries, and compares a separately pinned workspace and receipts before dispatch. This covers generated, stopped clusters. It cannot defend against a hostile process under the same UID racing filesystem access. Failover preserves fencing and one-use authorization. The aggregate requires exact integer evidence and ordered upgrade markers after successful probes.
- Keep raw logs private. The aggregate JSON excludes lab paths and exception messages, but Python stdout redirection does not capture inherited child stderr. PostgreSQL tools and rolling children may emit diagnostics on failure. The upgrade driver bounds each Python probe but lacks a single overall local timeout. CI limits the job to 15 minutes.
- No dependency or lockfile changes. Offline inventory only. A current advisory verdict remains with the durable CI audit. The dry run warned about LibreSSL and provides no vulnerability assurance.

## Independent evidence

Ran the following with /tmp/maple-durable-1223/env/bin/python. Pytest warned about unset asyncio_default_fixture_loop_scope.

```text
$ python -m pytest -o addopts= -q tests/durable/test_assurance*.py
.........................................................                [100%]
57 passed in 0.10s
$ python tools/check_secrets.py --base "$(git rev-parse 956fe5c)"
Secret scan clean across 7 commit(s).
$ python -m pip check
No broken requirements found.
$ /tmp/maple-g5audit-27461/bin/pip-audit --dry-run --path /tmp/maple-durable-1223/env/lib/python3.12/site-packages
INFO:pip_audit._audit:Dry run: would have audited 91 packages
```

Applied tools.check_secrets.has_secret to tracked and nonignored regular files before writing this report.

```text
working files 2261 matches 0
```
