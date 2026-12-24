# G5 security review · Phase 7

[ROLE: Security Reviewer] · 2026-12-24

Reviewed routing changes since ccfc5c3, including the initially untracked bridge and tests. The unrelated README title edit is excluded.

## Trust and failure boundaries

- The isolated broker, its exact ACLs and one workspace and capability per trust domain are essential. The existing TLS layer checks the configured CN and route, bounds the wire envelope and applies the separation policy. The new bridge requires the same lowercase login and Agent ID and rejects conflicting security and performance controls.
- PostgreSQL checks the local session and incarnation, both registered names, grants, capability and expiry. The definer routine fixes its search path and returns a boolean. SQL inputs are bound. The role names in test DDL come from a fixed tuple. The rotation test uses an argument array and temporary certificates. I found no new dynamic code, shell interpolation or weakening of TLS checks.
- A second connection holding the same certificate can use the named identity's live registration. The peer check identifies the principal only. Protect keys, stop the broker to evict sessions, drain database sessions and retire the grant and registration before replacement. Regranting alone can restore an unexpired registration. A grant change cannot recall an accepted frame or cancel a handler.
- The initial bridge let a stalled application accumulate unlimited work after the NATS buffer. Reviewed the fix and regression test. One event loop now checks the 128-message admission threshold before handing off and counts excess frames as refused. Filtered readers may return previously accepted items, so this threshold describes new admissions.

## Local evidence

I scanned added lines in the working diff and outgoing history for private key markers, credential URLs, literal passwords, API keys and common token formats. No match appeared. These pattern checks have limited coverage.

```text
diff 0
log 0
```

No dependency or lock change. I ran pip-audit with DNS and connections blocked, using cached responses without freshness checks for tools/durable-ci.lock plus installed nats-py 2.17.0. The client warned about LibreSSL and unhashed pins. This excludes newer advisories and native services.

```text
$ pip-audit --disable-pip --no-deps --strict -r /dev/stdin --progress-spinner off
No known vulnerabilities found
```

With nats and pg8000 imports blocked, constructing an Agent with an injected memory broker printed the following class name.

```text
MessageBroker
```

The offline bridge suite emitted a pytest-asyncio fixture scope deprecation warning. Live NATS and PostgreSQL execution belong to the separate QA run.

```text
$ .venv/bin/python -B -m pytest -p no:cacheprovider -o addopts= -q tests/broker/test_secure_agent.py
.............                                                            [100%]
13 passed in 0.15s
```

## Verdict

Pass for the isolated internal preview through fb6bc5d. The same fix also rejects nonprintable message types before they can reach the Agent's unknown-type log. Both review findings have regression coverage. This review gives no production or external release approval.
