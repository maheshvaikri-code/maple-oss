# G5 security review for distributed hardening

**Pass for local development at e3189f4.** Independent review of changes
since 98b90fc, excluding README. No open blocking findings. This assessment
does not authorize production rollout, promotion or destructive actions.

## Findings and trust boundaries

- **Resolved, low severity.** An artifact digest ending in a newline passed
  the inherited validation. Commit 11a06d9 checks the entire string in both
  validators. I confirmed rejection with a direct probe and ran the regression.
- **Provisioning consideration.** Reserve the worker capability
  `coordination`. It also permits registry participation under that name.
  Review pre-existing grants before installation. Every grantee can read
  all workspace checkpoints and write shared memory. The SQL checks
  session identity, locks grant rows, validates successors and fences writes
  by owner and unique version. Privileged schema owners and role provisioning
  remain trusted. Checkpoint ownership cannot stop external side effects.
- **Transport.** Dedicated certificate issuance, a trusted standalone broker
  and exact subject ACLs establish the sender. Both endpoints check the wire
  envelope and separation policy. JSON size, depth, duplicate keys and
  non-finite numbers are checked. Peers control metadata and unguarded
  payloads. Applications must validate message types and references before
  use. Notifications have no replay protection and cannot transfer ownership.
- **Storage and observation.** Reviewed fixed SQL, bound values, restricted
  function search path and read-only queries. Report readers need trusted
  access to cross-workspace metadata. Fencing and receipt completeness
  depend on external evidence. The SQLite path and roster belong to the
  collector. It must bind each producer to an authenticated route. Trace
  IDs confer no permissions. Evaluation frames carry a sequence and boolean.
- **Secrets and execution.** No new logging of message bodies or keys found.
  Tests generate disposable credentials and invoke the broker by argument
  list. CI verifies the driver and server artifact hashes before use. No
  new runtime dependency or unsafe object deserializer found.

## Independent evidence

Used Python 3.12, private Unix-socket PostgreSQL and loopback NATS. Ran
`python -m pytest -q -o addopts= -rs --tb=short` on the secure NATS,
coordination, readiness, secure handoff, distributed monitoring and boundary,
separation and CI workflow test files. The runner warned that the default
async fixture loop scope is unset.

```text
123 passed in 1.98s
Reference with extra trailing LF accepted: False
```

Scanned changed working files and outgoing Git history with patterns for
private key headers, common provider tokens, literal credentials and URLs
containing credentials. Pattern scans cannot rule out every form of secret.

```text
Working files scanned: 21 credential matches: 0
Outgoing log/patch credential matches: 0
```

Ran `pip-audit --local --progress-spinner off --timeout 5` in the test
environment. This covers installed Python packages. The native broker,
PostgreSQL binaries and hosted CI execution remain outside that audit.

```text
No known vulnerabilities found
```
