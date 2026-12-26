# G5 security review · Guardrail integrations

**Signed off for private development** by the Security Reviewer on the seven commits in `09c2d03..725fa0c` against the [brief](../briefs/guardrail-integrations.md) and [ADR 215](../adr/215-guardrail-integrations.md). No security blockers found in the diff. This review excludes live PostgreSQL execution and external release authorization.

## Threats and controls

The protected assets are connector credentials, effect authority, workflow data and reviewer identity. Untrusted operation arguments, results and synthetic fixtures cross the boundary. The main risks are dispatch after revocation and copying rejected content into a shared trace.

- Gateway retains exact grants, audit, approval and credential handling. It checks the tenant and expected allow decision, repeats the check after approval and resolution, and checks a detached result. Both adapters route through Gateway. A result denied after execution cannot undo the operation. Hosts must reconcile uncertain effects.
- The observer receives stage, effect and reason only. Exceptions cannot grant permission. Revision and elapsed time are checked again after the callback. Distributed workers still call the fenced dispatch operation before invoking the handler. A recorded evaluation alone provides no dispatch guarantee.
- GuardTrace validates codes, times, usage and IDs. Projection takes up to 256 ordered rows and discards actor, evidence and checkpoint data. The host remains responsible for opaque IDs, correct tenant and run association, private ledger storage and bounded synchronous callbacks.
- Replay uses flat synthetic values, a 64 KiB encoded fixture budget, 1,024 entries and 128 approvals. Only declared faults select synthetic behavior. No new SQL, shell, dynamic import, network, template or path construction from supplied data was introduced.

## Offline evidence

The tracked tree pattern scan checked provider tokens, private key headers, credential URLs and literal credential assignments. Four matches were a documentation placeholder and synthetic fixtures in existing tests. The same scan over outgoing patches and commit messages returned zero matches. The added Python lines had zero matches for dynamic evaluation, subprocesses, pickle, unsafe YAML loading, disabled TLS verification or embedded HTTP URLs.

The historical main CI log for `7783d26de0cd3257d7e6c7c3f82d961260773118` installed `.[dev,security,durable]` and ran pip-audit in JSON and console modes. Its output follows.

```text
2026-12-26T01:46:09.5603747Z No known vulnerabilities found
2026-12-26T01:46:10.3779469Z No known vulnerabilities found
```

`git diff --name-only 7783d26..725fa0c -- '*requirements*' '*lock*' pyproject.toml setup.py setup.cfg .github/workflows` returned no paths. The changes use existing modules and the standard library. The historical result covers that CI environment only. No fresh online vulnerability lookup was performed.

Local tests used the Python 3.12 environment with cache and bytecode writes disabled. Pytest also warned about the unset asyncio fixture loop scope.

```text
$ python -m pytest -p no:cacheprovider -o addopts= -q tests/autonomy/test_guard_observe.py tests/autonomy/test_local_bindings.py tests/{connect,harness,observe}/test_guardrails.py
..........................................................               [100%]
58 passed in 0.30s
```
