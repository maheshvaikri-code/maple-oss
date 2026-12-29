# G4 review · Phase 42 · 2026-12-28

Code Reviewer reviewed `a093d9fd..9733739e` against the [brief](../briefs/evidence-verification.md), [plan](../plans/evidence-verification.md) and [ADR 254](../adr/254-evidence-verification.md).

**Pass to G5.** No blocker, major, minor or nit findings.

## Scope and findings

- Archive checks reuse the existing scanners on the captured bytes. Exact wheel membership, RECORD coverage, runtime parity, source build inputs and legal files have negative tests. The verifier reads members without installing either artifact.
- The statement binds six locally recomputed digests and the expected context. Tests cover canonical bytes, altered subjects, wrong contexts, wrong keys, malformed receipts and generic failure output. The trial checks exact child results and repeats its positive control after the refusals.
- The CI step uses the existing lock constraints and precedes wheel installation and upload. Documentation and changelog describe the workflow. The operator remains responsible for matching the checkout to the revision and independently trusting the key. No release or public API changes.

## Local evidence

Used Python 3.12 and the staged 2.2.0 pair. The sample exercises the tools locally. Its provenance and hosted CI execution remain outside this review.

~~~console
$ git diff --check a093d9fd..9733739e
$ python -m pytest -o addopts= -q tests/test_{build_subjects,evidence_signature,evidence_statement,evidence_trial,supply_chain_workflow}.py
........................................................................ [ 47%]
........................................................................ [ 95%]
.......                                                                  [100%]
151 passed in 0.49s
$ python -m tools.evidence_trial "$(git rev-parse 9733739e)" review-42
{"negative_checks":3,"release_ready":false,"verified":true}
$ python -m tools.evidence_statement "$(git rev-parse HEAD)" review-42 | wc -c
     599
~~~

Pytest also emitted a deprecation warning on stderr about unset `asyncio_default_fixture_loop_scope`. A separate local import simulation initially omitted the compiled CFFI backend. Including that component of the locked CFFI package let collection run with site loading disabled and only cryptography, CFFI and pycparser supplied.

~~~text
ModuleNotFoundError: No module named '_cffi_backend'
['enterprise', 'inventory', 'license', 'notice', 'sdist', 'wheel']
~~~
