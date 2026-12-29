# Phase 42 · G5 security review

[ROLE: Security Reviewer] Independent review of `a093d9fd..9733739e` against the [brief](../briefs/evidence-verification.md), [plan](../plans/evidence-verification.md) and [ADR 254](../adr/254-evidence-verification.md). Enterprise and startup profiles enabled.

**Decision — local security review passes. Hold merge for hosted dependency audit evidence.** No critical, high, medium or low findings within the documented trust boundary. No risk exception requested. The offline review did not run a vulnerability audit. Require successful hosted audits for the reviewed revision, attach the job results and resolve any findings before G5 closes. The change reuses cryptography constrained by `tools/durable-ci.lock`. No lock or project dependency changes.

## Trust boundaries

- The operator protects a stable checkout, interpreter, dependency environment, key pin and expected revision and run. The verifier rebuilds all six digests and checks a fixed, typed statement with the existing Ed25519 library. Receipt input is length and alphabet constrained. Replay tracking, key custody and mapping a label to a checkout remain external.
- Both archives undergo size, entry, secret and path checks from captured bytes. The verifier compares runtime and legal files, checks wheel records and selected source build inputs and never installs or executes archive contents. Independent review of dependency declarations and remaining generated metadata still matters. A digest covers their bytes without validating their intent.
- The trial uses a process-local ephemeral key. Child verification uses an argument array, empty environment, fixed timeout and exact status and output checks. Failures produce generic CLI diagnostics. CI invokes the trial before installation and upload. Job-local signing establishes no independent builder authority.

## Local evidence

The working tree was clean at review start. The repository scanner covered the outgoing snapshots including HEAD. Focused pytest emitted a pytest-asyncio fixture scope deprecation warning.

~~~text
$ git status --short
$ python tools/check_secrets.py --base "$(git rev-parse a093d9fd)"
Secret scan clean across 6 commit(s).
$ python -m pytest -o addopts= -p no:cacheprovider -q tests/test_build_subjects.py tests/test_evidence_{signature,statement,trial}.py tests/test_supply_chain_workflow.py
........................................................................ [ 47%]
........................................................................ [ 95%]
.......                                                                  [100%]
151 passed in 0.38s
~~~
