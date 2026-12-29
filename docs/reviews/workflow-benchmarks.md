# G4 code review · Workflow benchmarks

Code Reviewer · 28 December 2026 · `0c6bb307..91a109c5`

**Pass to G5.** No blocker, major, minor or nit findings against the [brief](../briefs/workflow-benchmarks.md), [implementation plan](../plans/workflow-benchmarks.md) and [ADR 255](../adr/255-workflow-benchmarks.md).

## Scope and findings

- Traced the 18 independent invoice children through the existing barrier, per-invoice verification and metric checks. Each width appears twice in each position. Each child has a 60-second timeout. Warmup precedes the CPU interval and contributes to peak RSS. The parent verifies the expected width and settings before aggregation.
- Traced both recovery paths through approval, the first ledger audit and the final same-key audit. Each pair has a private directory and distinct databases. Tests cover malformed results, last-trial failure, native stdout suppression and descriptor restoration. A failed series yields no partial report.
- Checked the durable workflow and its regression test. The mandatory command follows the existing load check under strict Bash settings. The optional comparator adds no hosted service or dependency. The guide and recorded results separate timing boundaries, preserve release restrictions and disclose the Temporal diagnostics.

## Evidence

Focused local run at `91a109c5`. Pytest also emitted a pytest-asyncio deprecation warning about the unset default fixture loop scope. Output below is the test summary.

~~~text
$ python -m pytest -o addopts= -q tests/test_invoice_matrix.py tests/test_paired_recovery.py tests/test_durable_workflow.py
.........................................................                [100%]
57 passed in 0.33s
~~~

`git diff --check 0c6bb307..91a109c5` produced no output. This review used the recorded benchmark observations and service-free tests. It did not start databases, rerun the timings or execute hosted CI.

## Integration correction · `7278ae6e..acc444d7`

**Pass to G5. No findings.** A delayed Busy response now permits one final database acquisition with unchanged credentials and lease duration. No further sleep follows the deadline. Continued contention times out and revocation propagates. The polling budget bounds retries, while the final database call can complete later. No fencing logic or prior test assertions changed. Local `python -m pytest -o addopts= -q tests/test_recovery_gateway.py` reported `6 passed in 0.32s`. The live handoff and full suite remain separate integration checks.
