# Independent G5 QA · Phase 45

**Focused local verdict — PASS at 0d1adaa5** against base 8856655a, the enterprise qualification brief, frozen plan and ADR 257. One medium defect closed. No outstanding findings in the exercised scope. Full regression, hosted execution and security sign-off require separate evidence. No promotion or endurance testing.

## Finding and retest

**Medium · resolved**. At 78ddbf3a a mocked successful child with all four checks reporting 20 completions, median 700000000.0 ns and p95 700000000 ns passed three times. Twenty sorted samples require at least twice the median for positions 10–11, seven times its ceiling for 12–18, and twice the p95 for 19–20. The minimum for four checks was 30.8 seconds, beyond the deadline. The initial parser undercounted that minimum. Retested the same child at 0d1adaa5 with regression test `test_combined_minimum_exceeds_process_deadline`. Probe columns give per-check median, minimum batch duration in ns, passed and retained batches.

~~~text
700000000 30800000000 True 3
~~~

After the fix

~~~text
681818181 29999999964 True 3
681818182 30000000008 False 0
700000000 30800000000 False 0
750000000 33000000000 False 0
750000001 33000000044 False 0
~~~

## Local evidence

Python 3.12.16. Pytest emitted a deprecation warning for the unset asyncio fixture loop scope.

~~~sh
pytest -o addopts= -q tests/test_{enterprise_acceptance,enterprise_evidence,enterprise_qualification,qualification_batches}.py
~~~

~~~text
69 passed in 0.78s
~~~

1. The acceptance tests covered malformed first results, unexpected fields and types, reused dictionaries, missing coverage, both supported installation modes and valid v1 output.
2. Real child launches verified three fresh interpreters, four checks per batch, exact counts and aggregate fields. Fault injection covered timeouts, malformed output, inconsistent fingerprints, invalid timings, partial success and redaction.
3. The workflow test verified the unconditional command. I checked reproduction, limitations and rollback in the roadmap and ran both documented commands locally. The probe printed module, arguments, exit code and stdout/stderr byte counts, followed for JSON results by passed, release readiness, blocker count and exercise totals.

~~~text
enterprise_acceptance ['--iterations', '20'] 0 1565 0
True False 6 [80]
enterprise_qualification [] 0 1650 0
True False 7 [80, 80, 80]
enterprise_qualification ['unexpected'] 2 0 48
~~~

An additional parser probe used 500000000.0 ns medians and 1500000000 ns p95 values. For adjacent bounds, I reduced one median by half a nanosecond and, for the upper bound, increased its p95 by one nanosecond. The parser checks arithmetic feasibility. The process timeout separately enforces elapsed time.

~~~text
29999999999 accepted
30000000000 accepted
30000000001 impossible batch duration
~~~
