# MAPLE Observe G5 security review

24 December 2026 · Security Reviewer · eb32522..0b05a9d

**PASS for local development under ADR 190.** No blocking security findings in the ten reviewed commits. This sign-off covers the trusted POSIX operator and stable private filesystem described in the operator guide. It does not qualify a shared hosting service or production deployment.

## Review boundaries

- Sensitive assets include event metadata, producer keys, reports and backups. The highest-impact failures would be cross-tenant disclosure, ingestion of unauthorized records or recovery of expired observations.
- Bot recording requires explicit configuration. Its observation contains generated identifiers, time, outcome and duration alongside fixed labels and the tenant. Core projections omit prompt, response, workflow state and tool arguments. Operators must supply opaque IDs. Identifier syntax cannot detect embedded secrets, and predictable tool names can be inferred from their hashes.
- The CLI checks ownership, file mode, regular-file type and link count on keys and incoming batches. SQLite checks the tenant on each transaction and binds query values. Snapshots and exports publish private files without replacing existing destinations. Path checks rely on stable directories and trusted processes under the same account. Restrict stdout, reports and derivative copies separately.
- The importer authenticates bounded bytes before JSON parsing, checks canonical encoding and restricts origin to the configured producer and ledger tenant. The operator supplies the key mapping. Signatures provide no encryption or guarantee of measurement accuracy. Conflicts roll back the batch. Confirmed retention persists a replay floor. Restored backups require reapplication of current retention before use.
- HTML escapes dynamic labels and applies a restrictive content security policy. Prometheus uses fixed unlabeled numeric series. No new network listener, dynamic code execution, shell interpolation or unsafe object deserialization was introduced.

## Initial evidence through a861475

Local pattern scan of tracked and unignored files and the outgoing git log patches for private keys, provider tokens, credential-bearing URLs and quoted credential assignments. Output follows.

```text
Worktree paths: 1586 matches: 3
[('tests/autonomy/test_mcp_live_discovery.py', 24), ('tests/autonomy/test_server.py', 1073), ('tests/test_doctrine_state.py', 455)]
Outgoing patch matches: 0
```

The first two matches exercise invalid example.test URLs. The third uses an AWS example identifier in a rejection test. All three predate this change. The scan is pattern-based and cannot exclude arbitrary opaque secrets.

The packaging diff adds only a console entry point. Observe introduces no third-party dependency. Audit of the local verification environment exited 0.

```text
$ pip-audit --local --progress-spinner off
No known vulnerabilities found
```

Targeted storage, transport, CLI and adapter tests covered permissions, wrong origins, invalid signed payloads, replay, restart, concurrency, retention, rollback, restore and content exclusion.

```text
$ PYTHONPATH=.:apps/maple-bot/src python -m pytest -q tests/observe/{test_ledger,test_transport,test_cli,test_adapters}.py --disable-warnings | tail -8
============================== 42 passed in 8.08s ==============================
```

The environment also emitted a pytest-asyncio deprecation warning about the unset default fixture loop scope.

## Follow-up through 0b05a9d

**PASS under the same conditions.** Reviewed all three additional commits. They introduce no package dependencies. A pattern scan of the additional commit patches for credential assignments, provider tokens, private key headers and credential-bearing URLs returned `0` matches.

The directory lock covers exclusive creation through initialization. Only a newly created file may initialize. Existing zero-byte restores fail closed. The descriptor closes in a finally block. The five-second timeout bounds contention between cooperating openers on the same directory, including different ledger names. Use a local filesystem that supports directory flock. The lock is advisory and still requires stable trusted paths.

I held an exclusive lock on a temporary private directory and attempted to initialize a fresh ledger from a separate Python process. The child timed out without creating a file. Initialization after release succeeded.

```text
ledger directory busy file created: False
tenant after unlock: trial
```

Gate checks now require the relevant measured sample when a minimum count is configured. The targeted regression run included empty restores, concurrent initialization, and sparse quality and latency samples.

```text
$ PYTHONPATH=.:apps/maple-bot/src python -m pytest -o addopts='' -q tests/observe/{test_ledger,test_cli}.py
17 passed in 6.47s
```
