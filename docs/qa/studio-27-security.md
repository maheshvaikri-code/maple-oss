# Studio 27 security review

**G5 signed off for local integration at 6df69d4..9884ad8.** No blocking security findings against the [brief](../briefs/studio-27.md) and [plan](../plans/studio-27.md).

## Trust boundaries

Workspace records, connector credentials and workflow authority are the sensitive assets. Browser input could select a foreign scope, inject markup or trigger a live operation. The reviewed controls address those risks as follows.

- The three new evidence routes follow Studio origin, authorization and bounded JSON checks. Only a StudioData source and an empty object reach the projections. Each request checks current operator access before reading configured sources. Directory administration stays separate.
- Comparison binds SQL parameters and validates tenant, event identity, time and retention in one snapshot. It bounds rows, payload size, nesting and group counts. Responses omit raw events, models and tools. Installed checks tenant and workspace before reading manager metadata. Its 128-row projection uses actor counts and omits selectors, credential aliases and descriptions. The host must dedicate the ledger and manager to one workspace. The underlying tenant alone cannot establish workspace isolation.
- Only the disposable launcher seeds four fixed checks before serving. Campaign requests read scoped receipts. No browser path schedules jobs or grants worker rights.
- Builder sends bounded definitions through the existing author-only sandbox. Its HTML templates are static. Dynamic values use text or value properties. Export uses a local JSON blob and a fixed filename. The browser tests spawn the local lab with an argument array. No new shell interpolation, dynamic code execution or credential logging found. Browser behavior belongs to QA.

## Local evidence

Applied tools/check_secrets.py to outgoing history and its has_secret function to tracked and nonignored untracked regular files. The focused suite covered scope denial, payload mismatch, policy redaction, handler isolation and committed lab receipts.

```text
$ python tools/check_secrets.py --base "$(git rev-parse 6df69d4)"
Secret scan clean across 7 commit(s).
Working tree files 2687 findings 0
$ MAPLE_TEST_POSTGRES=1 python -m pytest -q -o addopts= tests/test_studio_{campaign,comparison,connect,sandbox}.py
35 passed in 1.16s
$ python -m pip check
No broken requirements found.
$ cd apps/maple-web && npm audit --offline
found 0 vulnerabilities
```

No dependency or lockfile changes. For pip-audit I disabled socket connections and used an in-memory requests adapter to read cached PyPI responses. The existing lock lacks artifact hashes. Offline checks cannot establish current advisory status. Refresh both audits before external release.

```text
$ pip-audit -r tools/durable-ci.lock --disable-pip --no-deps --progress-spinner off
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
```
