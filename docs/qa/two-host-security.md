# Two-host security and privacy review · G5

[Brief](../briefs/two-host.md) · [ADR-180](../adr/180-two-host.md) ·
[Plan](../plans/two-host.md) · `7ab8407..28cd905`

**Security Reviewer sign-off for K1 and K2.** No blocking findings in
the repository changes. This review was local. K3 and K4 require the
operator's live evidence, including teardown. No release approval.

## Boundaries

- Assets include the two disposable credentials, server key, queued work
  and existing host services. Wrong-role writes, misleading verification,
  disclosure of credentials and access to existing data would invalidate
  the trial.
- Preflight probes fixed paths with fixed arguments. The major must match
  the directory, all four tools must agree and the server reports must
  match. Three-host admission remains separate from this exercise.
- The CLI checks distinct bounded login names, exercise and request IDs,
  duplicate options and the configured login. Database authorization uses
  session_user and workspace grants at each operation. SQL values are
  bound. Reply checks the exact pending message and verify checks the
  complete echo. The proof assumes a fresh workspace with just the two
  designated mail logins.
- Only synthetic roles, exercise IDs, receipts, test content, grants and
  operational measurements are needed. No personal records or new vendor
  flows. Credentials stay out of CLI arguments and JSON errors. The lab
  checks for both passwords in its PostgreSQL log. The server private key
  stays in the private cluster. The client receives the public test CA.
- Reviewed local bootstrap, exercise, pair, controller and client scripts.
  The operator supplies trusted launch parameters, including the unit
  name and shell prefix. The bootstrap executes reviewed Python from a
  digest-checked archive. Its digest protects transfer integrity and
  assumes a trusted builder. Run with assertions enabled. The pair uses
  verified TLS and SCRAM through an explicit IPv4 loopback forward.
  Only the owner has local trust in the pair cluster.
- The operator confirmed strict SSH host checks, disabled agent and X11
  forwarding and a dynamic service user with loopback-only traffic,
  half a CPU, 512 MiB memory, 256 MiB temporary storage, 48 tasks and a
  240 second limit. Verify shutdown, unit removal and forward closure
  after execution. These settings come from the launch environment.

## Local evidence

The private PostgreSQL socket and loopback NATS lane used port 24622
for NATS. Pytest also warned about the unset asyncio fixture loop scope.

```text
89 passed in 12.21s
waiting for server to shut down.... done
server stopped
```

Unknown arguments, duplicate login options and malformed database
configuration with a synthetic password produced only these diagnostics
and exit codes.

```text
2 {"error": "INVALID_ARGUMENTS"}
2 {"error": "INVALID_ARGUMENTS"}
1 {"error": "INVALID_DATABASE_CONFIG"}
```

The outgoing history scan found zero credential-pattern matches in added
lines. The tracked-tree key scan matched a PEM marker assertion and an
example access key in security fixtures. Manual review found no credentials
in the changed files. No dependency declarations or licenses changed.

Local checks and wheel metadata comparison against the audited environment
produced the following output. RECORD checks establish internal consistency.

```text
No broken requirements found.
Bandit exit 0
23 matching distribution versions and consistent wheel records
```

The operator's captured `python -m pip_audit --local --skip-editable`
result for that environment follows.

```text
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Transfer minimization · closed for subsequent runs

The initial controller selected 227 Python files across tools, tests,
examples and benchmarks, including files unrelated to each lane. Earlier
runs used this broader source selection. No secret exposure was identified.
The operator reports adopting the revised controller from `linux3` onward.
I checked its local source. It selects six tool files for shared use,
includes the pair script only for the pair and confines tests and their
support files to the suite. The controller rejects absolute paths and
parent traversal and excludes symlink files. Both lanes retain the wheel
set. This correction applies prospectively.
