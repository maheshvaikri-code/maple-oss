# Phase 40 · G5 security review

[ROLE: Security Reviewer] Independent review of `9a7e01d3..b4cd3fc2` against the lifecycle brief, implementation plan and ADR 252.

**Local sign-off for the synthetic trial at `b4cd3fc2`.** The G4 index integrity blocker is resolved. Hold merge until the hosted dependency audit passes and any findings are dispositioned. No dependency or lockfile changes. I did not run a network audit locally.

## Failure output recheck at `b4cd3fc2`

Approved locally. The command writes fixed ASCII bytes with a single LF to stderr on refusal, without interpolating arguments or exception details. Optimized subprocess tests exercised UTF-8 and UTF-16 settings on POSIX. The unsupported-platform check simulated refusal before storage. Native Windows verification remains with hosted CI.

```text
python -m pytest -q --no-cov tests/test_retrieval_lifecycle.py
============================== 9 passed in 1.40s ===============================
```

## Index integrity recheck at `dbc25c4c`

My initial review of `ec16869b` missed that the row digest could remain correct while a damaged unique index prevented replacement of live content on deletion. The fix runs SQLite’s full integrity check inside the write transaction before accepting the digest or acting on rows. Only the single result `ok` permits access. All eight regression cases rejected the damaged file and verified unchanged bytes, including pinned recovery and deletion. A targeted credential pattern scan of the fix additions returned zero matches.

```text
python -m pytest -q --no-cov tests/autonomy/test_{corpus,corpus_recovery,scoped_search}.py tests/test_retrieval_lifecycle.py
============================== 83 passed in 1.15s ==============================
```

## Boundaries reviewed

- Document text, grants and recovery state are the protected assets. Wrong scope, revoked membership or a stale restore could expose retired text. The trusted host must authenticate the actor, select the file, supply time and keep the latest pin independently.
- Each timed operation checks the private file, scope, schema, state digest and watermark inside the operation. Writes use bound values and a serialized transaction. Grant comparison uses whole IDs. Only visible rows enter the new per-call index. Readers already holding a snapshot must drain before immediate revocation.
- The trial uses synthetic rows, private temporary files and aggregate output. No new external service, executable input, unsafe deserialization or interpolated SQL. The interrupted-write test runs fixed Python source in a child process using an argument list and a timeout.
- File checks assume a stable trusted directory. A hostile owner, untrusted database files, physical erasure and unpinned rollback are outside this assurance. Use clean closed copies at fresh paths with a trusted current pin.

## Initial local evidence at `ec16869b`

Pattern scan for provider tokens, private keys, URL credentials and credential assignments across outgoing additions and the 14 changed working-tree files, respectively. This was a targeted grep scan. Gitleaks was unavailable.

```text
0
       0
```

```text
python -m pytest -q tests/autonomy/test_{corpus,corpus_recovery,scoped_search}.py tests/test_retrieval_lifecycle.py
============================== 75 passed in 4.62s ==============================
python -O -m tools.retrieval_lifecycle
{"passed":true,"restored_documents":1,"scopes":3}
```

Pytest also emitted a deprecation warning about the unset asyncio fixture loop scope.
