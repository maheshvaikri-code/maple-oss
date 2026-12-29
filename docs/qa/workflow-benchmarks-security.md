# Phase 43 · G5 security review

Reviewed `0c6bb307..91a109c5` against the workflow benchmark brief, plan and ADR 255.

**Decision** — Local review passes. No critical, high, medium or low security findings within the documented trusted, disposable local setup. **Release sign-off remains pending** until the hosted strict dependency audit completes and any findings are resolved. No dependency or lockfile changes. The durable workflow retains its audit step. No network audit or services ran during this review.

- The hosted command adds only the synthetic matrix. It allows fixed widths, uses an argument vector and a 60-second child timeout, checks report size before parsing, rejects malformed settings and withholds partial results.
- The optional comparator creates private per-pair directories, retains synthetic ledgers and prints their paths on stderr. The existing fixtures use local sockets or loopback, verify approval and audit the two keyed calls. Native stdout redirection is process-wide and restored in a finally block. Keep this command isolated and logs private.
- Both collectors buffer output in memory. Their producers are trusted local code under the brief. The size check after capture does not bound memory for arbitrary producers. Neither command accepts an external report or endpoint.

Local evidence at `91a109c5` (pytest also emitted the existing asyncio fixture scope deprecation warning)

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 0c6bb307)"
Secret scan clean across 6 commit(s).
$ python -m pytest -o addopts= -q tests/test_invoice_matrix.py tests/test_paired_recovery.py
.................................................                        [100%]
49 passed in 0.05s
~~~

## Integration correction · 7278ae6e..acc444d7

**Findings** — None at any severity. A delayed Busy response permits one final database acquisition with the same owner, token, binding and five-second lease. Continued contention times out, revocation propagates and no local clock decision grants ownership. The polling deadline limits retries, while the final database call can finish later. No fencing or dependency changes.

**Decision** — Local G5 security review passes for the correction. Hosted dependency audit remains required for release.

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 7278ae6e)"
Secret scan clean across 1 commit(s).
$ python -m pytest -o addopts= -q tests/test_recovery_gateway.py -k busy
....                                                                     [100%]
4 passed, 2 deselected in 0.03s
~~~
