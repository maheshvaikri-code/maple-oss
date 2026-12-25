# MAPLE Connect qualification · 25 December 2026

[Plan](../plans/connect.md) · [Review](../reviews/connect.md) · [Guide](../connect.md)

## Work history

From dd1b399 on feat/maple-web, c375102 froze the contract and 58734b7 documented boundaries. cf4df88 and 36eac8f implemented local snapshots. 01fad80 added loopback MCP. 0f36386 scoped Core tools. 6dabc9c added host audit and credential resolution. e36f023 added the CLI and integrated MCP approvals. Full collection exposed a duplicate test_cli module. 42d2ae9 renamed only the new test. c2505f4 hardened argument expansion and audit callbacks. 7d1f194 and 80fa0ef versioned and protected the journal. 5c0d373 added the guide and c24797e clarified catalog descriptions.

## Results

macOS, Python 3.12.16. Runs overlap and must not be summed. The full repository run began at 42d2ae9 before the final regressions landed. The PostgreSQL and NATS run began at 7d1f194 with private local services. It included broker, durable, integration, monitoring and Connect suites with default marker exclusions disabled. Four skips concerned transport capability or installed-driver conditions and seven required additional opt-in drills. Services stopped afterward.

```text
========= 3358 passed, 147 skipped, 53 deselected in 280.50s (0:04:40) =========
1062 passed, 11 skipped in 72.02s (0:01:12)
```

Final source checks covered Connect, Core autonomy MCP and tools tests, and the MCP adapter. Black, isort and Flake8 passed on the package. Mypy also included Connect tests.

```text
176 passed in 0.84s
Success: no issues found in 164 source files
```

The separate attribution helper reported the same eight missing headers under maple/observe on dd1b399 and this branch. Connect modules include the existing project attribution. The pytest-asyncio fixture scope deprecation warning remains. No change to unrelated Observe files.

## Installed preview

The offline build used a git archive of c24797e and a staging-only development version. Installed the wheel with --no-deps into a fresh target using existing runtime dependencies. Ran the SDK guide, CLI lifecycle and copied Connect suite there. A separate version probe initially imported the baseline checkout from its current directory. Running from the artifact directory confirmed the staged module and installed version paths. The baseline still imported 2.2.0 with an empty registry when selected separately.

```text
Successfully built maple_oss-2.3.0.dev0+connect.c24797e-py3-none-any.whl
d635af8d67c9c524b82de87550b4aa15d278394522b62a5dbf5a228bc5541a82  maple_oss-2.3.0.dev0+connect.c24797e-py3-none-any.whl
[{"approval": false, "description": "Find an entry in inventory by exact ID.", "fields": ["id"], "name": "inventory.lookup"}]
{"id": "A1", "name": "Bolt", "quantity": 24}
107 passed in 0.27s
SDK example passed
Both temporary trial workspaces retired.
```

The local tests cover policy isolation, consent, credential rotation, failed audit storage, concurrency, corruption, schema identity, CLI and loopback MCP. No external integration, hosted service, production readiness, cross-platform certification or model evaluation is claimed.
