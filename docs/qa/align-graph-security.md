# Security council review for graph alignment

**PASS for public repository source merge only** · [ROLE: Security Reviewer] · `7783d26..3811dc652fe3e8c357bd6fdffcc566f714efebaa`. No blocking finding in the reviewed scope. This decision excludes release, deployment and operation with untrusted workers.

I reviewed the guardrail, graph and enterprise operations briefs against the combined change. Local review binds the visit and state to a single-use approval. Connect rechecks the tenant policy after approval and credential callbacks. The SQL definer fixes its search path, checks the worker generation and lease, checks the reviewer grant again at consumption and records effect intent before dispatch. This depends on trusted workers running the pinned code and declaring every effect. The authority cannot verify a worker's handler implementation.

Designer restricts the listener to loopback, checks Host and Origin, limits request size and nesting, and enforces auditor restrictions in Studio. Its CSP allows inline styles for presentation while restricting scripts to the same origin. Operations generates identifiers locally and validates a closed event field set. Hosts must isolate sinks and keep the rotation directory private. I found no added dynamic code evaluation, shell dispatch or unsafe deserialization in application code.

## Public source exposure

I reviewed the additional README badge and logo changes and the Designer recovery warning through `3811dc6`. No runtime or test file changed after `d890ea4`. The badges use public shields.io labels. The docs distinguish simulated local execution from durable recovery. I rescanned outgoing commits and the diff through `3811dc6`. The two binary additions show a synthetic invoice graph and aggregate incident counts. I inspected both images and found no visible credentials, browser addresses, customer records or private identifiers. The PNG chunk inspection returned the following.

```text
graph-designer [b'IDAT', b'IEND', b'IHDR'] trailing bytes 0
enterprise-operations [b'IDAT', b'IEND', b'IHDR'] trailing bytes 0
```

## Independent local evidence

Using Python 3.12.16 from the sibling maple-oss environment, I ran the following at `d890ea4`. Pytest emitted a warning about the unset asyncio fixture loop scope. This selection excludes real PostgreSQL contention and browser qualification.

```text
python -B -m pytest -o addopts= -p no:cacheprovider -q tests/autonomy/test_{stage_policy,agent_stages,workflow_stages,local_bindings,graph_definition}.py tests/{connect,harness,observe}/test_guardrails.py tests/designer tests/operations tests/durable/test_{guard_step,guarded_plan}.py
312 passed in 1.68s
```

A local pattern scan covered common key prefixes, private key headers, credential URLs and literal secret assignments across outgoing patches, the net diff and nonignored working files. The tree matches were pre-existing fixtures and assertions in tests, including example credentials and synthetic scoped tokens.

```text
log -p candidates 0
diff candidates 0
tree candidates 10
```

Dependency declarations and lockfiles are unchanged. The pyproject change adds Designer assets. I matched installed distributions by normalized name and version against local pip-audit advisory responses.

```text
installed 70 matched 69 oldest 2026-12-25 02:33:02+00:00
unmatched [('python-discovery', '1.9.16')] findings []
```

The unmatched package belongs to virtualenv tooling and is absent from the project requirements. Its status remains unknown. This offline check provides no live advisory assurance. Refresh the audit in release CI before promotion.

## Public source merge follow-up for `b86260f..cbd6ab0`

**PASS** for this test-only delta. The single patch contains no credentials, runtime changes or new dependencies. The console test retains the redaction and failure checks on all systems and all ledger publication and tenant assertions on POSIX. Elsewhere it checks the existing refusal in `maple/observe/ledger.py::_private_path` and confirms no file exists. I ran the test module locally and separately simulated a non-POSIX platform by replacing the ledger module's os reference with a namespace whose name was nt. Native Windows remains unverified here.

```text
python -B -m pytest -o addopts= -p no:cacheprovider -q tests/operations/test_operations_console.py
5 passed in 0.07s
ledger requires POSIX private storage exists False
```
