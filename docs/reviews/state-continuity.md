# G4 code review · State continuity

**Pass for the local synthetic preview.** Code Reviewer, 2026-12-23.
Reviewed the changes since c43fdec through ac2585c and the working
files, including exchange.py (SHA-256 prefix fe1f42c82f8d), against
the [brief](../briefs/state-continuity.md), [decision](../adr/176-state-continuity.md)
and [plan](../plans/state-continuity.md). Excluded README edits.

## Findings

- **Minor, resolved** in maple/durable/exchange.py, reply and status.
  Both accepted 36 hyphens as an identifier and returned the wrong error.
  The builder added UUIDv4 validation to Python and SQL, plus direct and
  client regression cases. Calling both methods with `"-" * 36` against
  fresh PostgreSQL clusters produced the following before and after.

```text
status FORBIDDEN
reply FORBIDDEN
```

```text
status INVALID_OPERATION
reply INVALID_OPERATION
```

- **Coverage gap, resolved** in tests/durable/test_exchange.py.
  A regression now grants both logins in two workspaces, reuses a key,
  verifies distinct receipts and rejects a cross-workspace reply or
  status lookup. It checks that both original requests remain pending.

## Scope and evidence

Reviewed transcript bounds, conflicting retries and independent fact
versions. Checked session-bound mail permissions, JSON null replies,
duplicate submission races and grant removal. Reviewed recovery against
concurrent regrant, repeated scans, revoked successors and stale rules
after a handoff. The grant table lock can delay unrelated grant changes.
The operator guide documents this limit. No change to legacy Agent routing.

Ran the four modules on a private PostgreSQL socket with
MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1, including the
three-process recovery and stopped-cluster copy. The initial run gave
`18 passed in 3.50s`. After the fixes, the same command produced the
following summary. Pytest also warned about the unset asyncio fixture scope.

```sh
python -m pytest tests/durable/test_state_continuity.py tests/durable/test_succession.py tests/durable/test_exchange.py tests/durable/test_shared_context.py -q -o addopts= -rs --tb=short
```

```text
.......................                                                  [100%]
23 passed in 3.88s
```

Ran Black on all seven Python files, Flake8 and mypy on the three new
modules with the repository CI options. The environment lacks Ruff.
An initial mypy run without CI options reported missing types for pg8000,
psutil and streamstore in imported modules. CI uses --ignore-missing-imports.

```text
All done! ✨ 🍰 ✨
7 files would be left unchanged.
0
Success: no issues found in 3 source files
```

No open blockers or major findings. G5 owns packaged-kit verification.
This review makes no claim about host failover or external side effects.
