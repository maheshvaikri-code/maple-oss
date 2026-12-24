# Site qualification · G5 security and privacy

**Pass for the local synthetic kit.** Reviewed a612516 through c73aa56,
excluding the unrelated README edit, against ADR-179 and S1–S4.
This review grants no authority for remote access, promotion, production
use or release.

## Boundaries and privacy

- The workflow accepts constrained IDs, two distinct role names and a
  synthetic marker. It uses existing database grants and bounded connections
  with hostname verification over TCP. Verification checks the submitter,
  completing principal, task, marker and exact synthetic result without
  submitting. Only IDs and allowlisted errors cross the command boundary.
  Reserve an isolated test database and dedicated workspace. An incorrect
  task can consume a retry after claim.
- The custodian validates policy, holds and separately pinned audit bytes.
  Directory-relative operations reject symlink traversal. Exclusive staging,
  no-replace publication and verified readback protect against cooperating
  writers. Preserve independent pins and check full interval coverage.
  Owner-only mode bits cannot protect against administrators or permissive
  ACLs. Custodians must secure the path and storage. There is no purge.
- Host reports contain the exercise, wheel digest and version, role, system,
  architecture, Python and PostgreSQL versions, collection time and a
  per-exercise pseudonymous fingerprint. Raw machine identifiers stay local.
  Reports expire for validation after 900 seconds. This does not erase
  copies. Use fresh exercise IDs, private storage and authenticated transfer.
  Keep the data synthetic and identifiers nonpersonal. No new vendor,
  telemetry, dependency or license change. Unsigned reports rely on honest
  hosts, trusted tools, trusted parent directories and synchronized clocks.
  They cannot establish installed-code integrity or independent failure domains.

## Correction review

The preflight guard rejects unsupported systems before opening reports or
wheels. The non-POSIX storage test checks rejection before writing. The
harness resolves its temporary parent, limits its byte length for sockets,
requires root or current-user ownership throughout the path and rejects
group or other write access without sticky protection. The operator must
still supply a trusted local temporary root. A separate check of the
directory created by mkdtemp returned the following result.

```text
owner matches: True mode: 0o700
```

## Evidence

The independent PostgreSQL run covered harness, workflow, handoff, archive,
preflight, audit, reconciliation and identity tests with a private socket
and loopback broker. Pytest also warned about the unset asyncio fixture
loop scope. Credential-pattern checks covered added lines in the diff and
outgoing patches, including keys, token prefixes and credential URLs.

```text
77 passed in 10.48s
log 0 credential candidates
diff 0 credential candidates
```

Local pip check and the build's recorded pip-audit --local --skip-editable
result follow. An independent offline audit could not refresh an uncached
PyPI entry, so the vulnerability result comes from the build log.

```text
No broken requirements found.
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

Bandit returned findings. The following totals come from the JSON scan
of maple and tools, then the nine changed Python files including tests.

```text
{'CONFIDENCE.HIGH': 60, 'CONFIDENCE.LOW': 0, 'CONFIDENCE.MEDIUM': 9, 'CONFIDENCE.UNDEFINED': 0, 'SEVERITY.HIGH': 0, 'SEVERITY.LOW': 63, 'SEVERITY.MEDIUM': 6, 'SEVERITY.UNDEFINED': 0, 'loc': 67368, 'nosec': 0, 'skipped_tests': 1}
{'CONFIDENCE.HIGH': 99, 'CONFIDENCE.LOW': 0, 'CONFIDENCE.MEDIUM': 2, 'CONFIDENCE.UNDEFINED': 0, 'SEVERITY.HIGH': 0, 'SEVERITY.LOW': 99, 'SEVERITY.MEDIUM': 2, 'SEVERITY.UNDEFINED': 0, 'loc': 1383, 'nosec': 0, 'skipped_tests': 0}
```

- B108 flags the fixed /tmp parent. Six existing durable
  drills use mkdtemp or TemporaryDirectory. The handoff and harness tests use
  TemporaryDirectory. These create unique private directories atomically
  under the trusted system temporary root.
- The only two new runtime lows are B404 and B603 in site_preflight.
  Probes run fixed absolute executables with fixed arguments, no shell,
  a minimal environment, closed input and a five-second timeout.
  Test subprocesses use the running interpreter with argument lists and
  timeouts. The 89 B101 findings are pytest assertions.
- Existing lows include exception handling, subprocesses, assertions,
  scheduling randomness, token event names and a pickle import. The existing
  B301 suppression is on the restricted deserializer. Site reports use
  bounded JSON and audit batches use canonical ASCII. This change adds
  no suppressions and introduces no new use of that deserializer.
