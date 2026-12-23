# G5 security review of MAPLE Harness

**PASS for local preview** · Security Reviewer · December 23, 2026

Reviewed cde65c5 through cbe98d0 against the harness brief.
Excluded the unrelated README.md edit. No blocking findings.

## Boundaries checked

- Tool side effects require an allowlisted registration and sufficient
  call and spend budgets. Protected calls require literal True on a
  detached argument copy. The runner rechecks the cooperative deadline
  before dispatch. Reports omit arguments, results and callback errors.
- Inspection uses the existing authenticated status operation. It checks
  workspace and UUID, bounds returned task fields and supplies fixed
  guidance. The private database tests exercised denied peers and wrong
  workspaces, unchanged history and opaque reconciliation.
- The drill runs approved local binaries via argument arrays with timeouts
  and a minimal environment. Its fixed Python child script runs in isolated
  mode and kills only itself after the synthetic provider commits. SQLite
  keys use bound parameters. Local PostgreSQL trust applies inside a private
  temporary directory with TCP disabled. Synthetic roles are separate
  database logins controlled by the same lab operator.
- Operators must trust the Python host, tool objects, callbacks, PATH and
  PostgreSQL installation. Keep tool names public and labs private. Host
  code must bound incoming payloads before constructing calls. The encoded
  size check occurs after serialization. Handlers need their own timeouts.

## Evidence

Ran the initial suite at ae2c1a0 using a fresh private PostgreSQL 17 lab with
MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. The CLI drill used
its own second cluster. Pytest also warned about the unset asyncio fixture
loop scope.

```text
$ python -m pytest tests/harness -o addopts= -q
....................................................................     [100%]
68 passed in 3.02s
lab stopped: True
```

Rechecked the CLI and runner through cbe98d0. Expected output is copied
before approval or tool execution. Use plain JSON data because custom
Python copy hooks execute in the trusted host. Verdicts use Python
equality, so callers needing strict result types must validate them.
The CLI and SDK bound spending at 2^53 − 1. An additional two-call check
charged that maximum once, preserved it through JSON serialization and
denied the second dispatch.

```text
$ python -m pytest tests/harness/test_{cli,runner}.py -o addopts= -q
.....................................................                    [100%]
53 passed in 0.05s
delta credential pattern matches: 0
cost_limit 9007199254740991 1
```

Scanned scoped Git patches, outgoing commit history, staged changes and
untracked files for private key headers, common provider tokens, URL
credentials and literal password, token, secret or API key assignments.
Reviewed output paths and CLI diagnostics separately.

```text
credential pattern matches: 0
$ python -m pip check
No broken requirements found.
```

No dependency manifest changes. Reviewed the existing harness quality log
from the same environment for `python -m pip_audit --local --skip-editable`.
This review made no external requests. The editable project itself received
source review.

```text
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```
