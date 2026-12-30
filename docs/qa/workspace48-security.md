# Phase 48 G5 security review

**Approved for the private synthetic lab** at `57869def..563e026a` against the Phase 48 brief, plan and ADR 261. No blocking security findings in the reviewed change. External release and production use remain outside this decision.

The sensitive assets are launch keys, synthetic conversations, decisions and evidence. Browser requests, database state and optional Qwen replies cross trust boundaries. The primary risks are disclosure across tenants or roles, approval of a different revision, and leakage of draft text through reporting.

- Workspace and Studio bind to loopback, validate host and origin, compare bearer secrets with `compare_digest`, limit concurrency and bound request bodies. Workspace resolves tenant and actor from launch keys. The server checks the action against the role. The review projection excludes draft-only threads and history. Separate Studio listeners accept only a snapshot request with an empty object and their own key.
- The launcher requires the named lab database and a Unix socket. Durable checks the socket type, enclosing directory owner and permissions, and sets lock and statement timeouts. SQL uses fixed schema-qualified tables and parameters for runtime values. Test-only database names use a constant prefix and generated UUID hex. The tenant lock protects the final version check. State and the audit digest commit together. Triggers reject ordinary changes to existing evidence.
- Connect grants only handbook lookup to the two authors per tenant. Qwen is opt-in, uses a fixed loopback address, limits history to three turns and bounds response size and time. The parser rejects tool calls and malformed replies. Browser output uses text nodes. Reporting selects only metadata, including a server-generated trace. It omits text, content digests, receipts and client IDs.
- The trusted operator sees every launch key on stdout. Keep this stream private and distribute keys separately. Browser logout clears local state. Restart the relevant launcher to invalidate copied keys. Trust the local process listening on port 6930 before enabling Qwen. The database owner controls retention and can alter triggers.

## Follow-up through `563e026a`

The store rejects unknown tenants and invalid roles before opening a transaction. A regression test fails if denied calls reach the database. The launcher and answer path restrict model selection to `qwen3-8b` and `qwen3-1.7b`. Bare `--qwen` retains 8B. A mismatched response fails without substitution. Checks used a loopback stub and synthetic replies only.

The gateway records the configured identifier for generated turns. Both application validation and the SQL constraint restrict non-null `model_id` values to the two allowed names on model events. Studio renders `modelId` as text and leaves older model events unidentified. Existing lab schemas need the explicit installer before use.

## Local evidence

```text
$ python tools/check_secrets.py --base "$(git rev-parse 57869def)"
Secret scan clean across 8 commit(s).
$ git diff --name-only 57869def..563e026a -- '*.py' | xargs bandit -ll -q && echo "Bandit OK"
Bandit OK
$ python -m pytest -o addopts= -q tests/test_workspace_{answer,telemetry,team}.py
.................................................                        [100%]
49 passed in 2.42s
$ python -m pip check
No broken requirements found.
$ (cd apps/maple-web && npm audit --offline --ignore-scripts)
found 0 vulnerabilities
```

The working copies of changed files were checked with `tools.check_secrets.has_secret`. The storage suite ran via `pytest.main(["-o","addopts=","-q","tests/test_workspace_pg.py"])` with `MAPLE_TEST_POSTGRES=1` inside `tests.workspace_team_lab.cluster()` on its private socket. Both pytest runs also emitted the pytest-asyncio fixture scope deprecation warning.

```text
22 files, 0 possible secrets
.......                                                                  [100%]
7 passed in 0.54s
```

No dependency manifest or lockfile changed. The Python consistency check and offline npm result leave current advisory coverage unverified. Local `pip-audit` was unavailable and network use was restricted to loopback. Retain the online dependency audits in security CI before release.
