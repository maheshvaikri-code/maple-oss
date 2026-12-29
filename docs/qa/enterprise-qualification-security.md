# Phase 45 · G5 security review

**Decision — local security sign-off for the trusted offline scope.** Reviewed `8856655a..78ddbf3a` against the enterprise qualification brief, plan and ADR 257. No critical, high or medium findings. Hosted dependency audits and other required checks remain mandatory before merge. Release authority remains with the human.

## Findings and boundaries

**Low — stdout buffering.** In `tools/_qualification_batches.py`, `subprocess.run` collects stdout before the parser applies its 4,096-byte limit. A malfunctioning worker could consume excess memory within the deadline. The fixed local worker emits a small projection from four known fixtures and accepts no user parameters. Keep this restricted to trusted code and interpreters. Bound reads during capture if the worker ever accepts external input.

The assets are report integrity and the confidentiality of fixture details. A malformed result, partial run or diagnostic mixed into the pipe could otherwise produce false success or expose private details in CI. The fixture validator copies flat data and checks exact field types, counts and labels. The worker uses a fixed argument list and checkout, ignores Python environment overrides, and has disconnected stdin, discarded stderr and a 30-second timeout. The parent rejects duplicate fields, invalid timings, missing coverage and differing fingerprints. Only validated aggregates survive failure. Fingerprints establish consistency within the run and confer no authority to promote.

The workflow adds a literal command with no new permissions, secrets, actions or dependencies. No new shell interpolation, unsafe deserialization, production access or authorization changes were found.

## Local evidence

The working tree was clean at the reviewed head before this report. The focused tests include three real worker processes, simulated timeouts, malformed first results, drift, redaction and CLI exit behavior. Selected output follows.

```text
$ python tools/check_secrets.py --base "$(git rev-parse 8856655a)"
Secret scan clean across 4 commit(s).
$ pytest -o addopts= -q tests/test_{enterprise_evidence,enterprise_qualification,qualification_batches}.py
...........................................................              [100%]
59 passed in 0.62s
$ python -m pip check
No broken requirements found.
```

Pytest also emitted a deprecation warning for the unset asyncio fixture loop scope. The offline dependency check verifies installation consistency only. No network vulnerability audit ran in this review. Require the hosted audit results on the merge candidate and resolve any findings before merge.

## Timing follow-up at `0d1adaa5`

**Final local decision — sign-off maintained.** The delta from `78ddbf3a` tightens the minimum elapsed time calculation after validating the numeric fields. For 20 sorted integer samples the middle pair sums to twice the median, the next seven samples reach at least its ceiling and the final two reach at least p95. The new test correctly rejects a combined minimum of 30.8 seconds against the 30-second limit. No new security findings. The low stdout buffering finding and hosted audit requirement remain.

```text
$ python tools/check_secrets.py --base "$(git rev-parse 8856655a)"
Secret scan clean across 5 commit(s).
$ pytest -o addopts= -q tests/test_qualification_batches.py
....................................                                     [100%]
36 passed in 0.57s
```
