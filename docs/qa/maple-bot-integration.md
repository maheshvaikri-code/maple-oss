# Local preview verification · 24 December 2026

Candidate 5de966f, macOS arm64. [QA](maple-bot.md), [security](maple-bot-security.md), [review](../reviews/maple-bot.md). Later edits document the same implementation.

## Bot checks

Ran both tests/test_bot_*.py modules on each interpreter. In version order, CPython 3.10.22, 3.11 and 3.12.16 (independent review).

```text
48 passed, 1 warning in 4.74s
48 passed in 2.96s
48 passed in 3.60s
```

The 3.10 test environment lacked the asyncio plugin for the repository's asyncio_mode setting. The other environments warned about the default asyncio fixture loop scope. Bot tests are synchronous. Black, isort and flake8 passed across Bot source and tests. Strict mypy with silent imported-module checks reported

```text
Success: no issues found in 5 source files
```

## Full checkout

Ran `python -m pytest tests -q -o addopts= -rs --tb=short` with a temporary PostgreSQL cluster on a private socket and a loopback NATS server. Both stopped after testing.

```text
3342 passed, 15 skipped, 5 subtests passed in 315.04s (0:05:15)
```

Two skips required an absent NATS driver, two concerned transports without security enforcement, three required protobuf and eight required opt-in PostgreSQL drills. No Bot tests skipped. No hosted Bot CI or remote trials.

## Local wheel

Built with python -m build --wheel apps/maple-bot. Installed the wheel offline into an isolated environment containing Core and its dependencies. pip check, bookstore question and leading-newlines probe excerpts follow.

```text
No broken requirements found.
[pickup.md:1-5]
[lines.md:1001-1001]
```

Local wheel SHA-256 `1ebdd4b6a2ed5de0557bb3187e0afbca234cafa7350893a6ecf6a437ce4fc86e`. Development build only. No registry upload, tag or release.
