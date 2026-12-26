# Phase 8 · G5 security review

**Pass for local synthetic qualification** of `3d78f81..6ce9269` against the
[brief](../briefs/graph-qualification.md). No blocking findings. This
decision covers the test and documentation changes only.

## Boundaries and residual risks

- The upgrade driver extracts a pinned local Git tree into a private temporary
  directory. It clears the remote database host and password, sets a private
  Unix socket, and disables TCP listening. PostgreSQL trust authentication
  assumes a trusted OS account. Processes sharing that account could act as
  the cluster owner. The lab retains its logs, receipts and database on exit.
  Keep that directory private and verify shutdown after an interrupted start.
- The probe checks the source tree, lab path, socket and assertion mode before
  database operations. Stage selection is fixed. SQL statements are static.
  The previous worker gets only the legacy capability. The new worker and
  reviewer use separate logins. The final check requires revoked admission.
- The separate pytest fixture still trusts the operator's explicit database
  configuration. Use only an isolated test cluster. The bounded queue carries
  synthetic results between trusted child processes. No registration tokens
  are returned. Barrier, join and result waits have time limits.
- New browser steps reuse the loopback origin filter and separate role pages.
  They use fixed selectors and fixture values, bounded navigation and existing
  page timeouts. No new credential output, external request or live effect
  was introduced.

## Independent evidence

`git diff --check 3d78f81..6ce9269` and `bash -n tests/durable/qualify_upgrade.sh`
were silent. Running `python -B -O tests/durable/upgrade_probe.py seed` outside
the lab refused execution.

```text
Use qualify_upgrade.sh with assertions enabled
```

A local pattern scan for private key headers, common provider tokens and URL
credentials covered the four outgoing patches, net diff and nonignored worktree.

```text
outgoing 0
diff 0
worktree matches ['tests/autonomy/test_mcp_live_discovery.py', 'tests/autonomy/test_server.py', 'tests/test_doctrine_state.py']
```

Those unchanged fixtures contain example.test URLs and an example access key.

No dependency changes. Ran `pip-audit --local --progress-spinner off` in
the test environment with network connections blocked and the HTTP transport
restricted to cached PyPI responses. Independently matched installed package
names and exact versions against the cache and checked nonwithdrawn advisories.

```text
No known vulnerabilities found
inventory 91 matched 91 missing []
cache dates 2026-12-25 2026-12-25
advisories []
```

Coverage ends at that cache snapshot. No online refresh or Node advisory audit
was performed. Refresh dependency checks before public release. Integration
runs and wheel verification belong to the separate QA report.
