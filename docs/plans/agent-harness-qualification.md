# Acceptance plan for the local Agent Harness

Use the checkout on an ordinary POSIX account. Keep all inputs synthetic. Use distinct private directories for every test. The target is a local machine. The results do not establish a multi-host SLA.

| Phase | Acceptance exercise | Failure signal |
| --- | --- | --- |
| 81 | Run a complete team via the host and run the existing test harness independently | Existing commands change behavior or a run bypasses native agent execution |
| 82 | Pass prior frames to the next specialist under a UTF-8 byte limit | A partial or over-budget entry survives |
| 83 | Register skills and stage predicates, refuse an unknown skill or rejecting hook | A refused turn yields a usable result |
| 84 | Cause explicit unavailability before a turn, then lose a response after invocation | A second agent executes after uncertain work or the budget can be exceeded |
| 85 | Process a bounded synthetic artifact and attempt unknown operations and paths | A caller controls a process argument or writes outside private scratch storage |
| 86 | Advance two specialists manually and race two clients on the same revision | A second claim wins or a stale step advances the next specialist |
| 87 | Reopen between commits and kill a worker after a claim | The committed predecessor repeats or the ambiguous turn can be claimed again |
| 88 | Submit, approve, deny and try self-approval, a stale approval and a forged role | A runner releases a result or a decision changes twice |
| 89 | Replay and fork without executing a handler | History mutates, approval carries over or the parent is charged |
| 90 | Test Studio interaction and the visual matrix from DESIGN.md | An expired session retains access, a retry creates a duplicate or a control becomes unreachable |
| 91 | Present foreign identifiers, malformed requests and expired or reused codes | Cross-tenant data or raw failure details escape |
| 92 | Run concurrent complete sessions against the same file and collect elapsed time | Missing receipts, unexpected errors, duplicate steps or corrupt journal |

Run the existing test suite with the disposable broker and PostgreSQL lanes where available. Record skipped cases and separate the baseline from new module coverage. Run the browser driver against the actual local host and inspect the screenshots. Preserve all checks if infrastructure is unavailable.
