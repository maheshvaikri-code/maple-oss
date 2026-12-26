# Independent G5 QA · Supply chain

**Candidate** b056bde..23b925b · Python 3.12.16 · 2026-12-26

**Verdict — FAIL, return to G3.** AC3 requires malformed scanner evidence to fail closed. The Bandit validator returned success for contradictory severity counts.

## Execution

From the root with /tmp/maple-durable-1223/env/bin/python as python in zsh, the focused run produced this output after a pytest-asyncio fixture scope deprecation warning.

```text
$ python -m pytest -q -o addopts= tests/test_{check_secrets,distribution_secrets,lock_inventory,python_reports,supply_chain_workflow,web_audit}.py
........................................................................ [ 68%]
.................................                                        [100%]
105 passed in 1.21s
$ python tools/check_secrets.py --base $(git rev-parse b056bde)
Secret scan clean across 7 commit(s).
```

- AC1 passed for this range and the synthetic Git and distribution fixtures, including removed credentials, invalid history and redaction.
- AC2 passed the lock fixtures. An independent Python subprocess check compared two inventory runs byte for byte and recomputed each source digest with hashlib. It printed `Deterministic components: 27 digests verified: 2`.
- AC3 passed the offline Web audit and workflow fixtures. The additional Python evidence checks below failed. Operator documentation remains pending.
- AC4 local execution only. No network requests or dependency changes. The full regression run and security verdict are separate.

## Blocking reproduction · AC3

In an empty temporary directory create an empty maple/x.py and bandit-report.json. Use empty results and errors arrays, with metrics containing only _totals and maple/x.py. Run python with the absolute path to tools/check_python_reports.py and arguments `bandit 0`. In the first case set all four SEVERITY counts (LOW, MEDIUM, HIGH, UNDEFINED) in _totals to false and file metrics to null. In the second use integer zeros in _totals and set file metrics to `{"SEVERITY.HIGH":1}`. The probe printed these exit codes and stdout.

```text
Boolean severity counts, null file metrics: 0 Bandit covered 1 files with 0 low findings.
HIGH per-file, zero total: 0 Bandit covered 1 files with 0 low findings.
```

Require integer counts and check each file against findings and totals. Add both regression cases. A local Bandit run with JSON output to a temporary file yielded `status 1 results 52 errors 0` with 52 low and zero higher findings. The contradiction was synthetic.

## Recheck · b056bde..c1c6110

**Independent focused QA verdict — PASS.** This supersedes the AC3 failure above. Both reproductions now fail closed, the regression cases exercise malformed counts and actual Bandit evidence passes. The operator guide covers comparison semantics, supported formats, rotation, rollback, blind spots and hosted release prerequisites. Its eight links resolve locally.

```text
$ python -m pytest -q -o addopts= tests/connect/test_credentials.py tests/connect/test_vault.py tests/test_{check_secrets,distribution_secrets,lock_inventory,python_reports,supply_chain_workflow,web_audit}.py
........................................................................ [ 37%]
........................................................................ [ 74%]
.................................................                        [100%]
193 passed in 1.71s
$ python tools/check_secrets.py --base $(git rev-parse b056bde)
Secret scan clean across 9 commit(s).
```

The same pytest-asyncio deprecation warning appeared. Repeating the independent probes, checking local links and validating fresh output from `python -m bandit -r maple/ -f json -o <temporary-report>` gave the following.

```text
Deterministic components: 27 digests verified: 2
Operator links resolved: 8
Boolean severity counts, null file metrics: 1 Python scanner failed or evidence was incomplete. Review locally.
HIGH per-file, zero total: 1 Python scanner failed or evidence was incomplete. Review locally.
Real Bandit report: 0 Bandit covered 224 files with 52 low findings.
```

Full regression and security sign-off remain separate. No live advisory calls or hosted execution.

## Synchronization recheck · c1c6110..35204e4

**PASS for the test-only delta.** The previous regression run reported zero backpressure. The revised real-broker test waits for a warm-up delivery to enter the handler, then verifies three successful sends and 37 queue refusals while delivery is held. It retains the original assertions, checks the precise counter and releases the handler in cleanup. No production files changed.

```text
$ python -m pytest -q -o addopts= tests/monitoring/test_metrics.py
........................................................................ [ 75%]
........................                                                 [100%]
96 passed in 0.40s
```

The same fixture-scope deprecation warning appeared. A fixed stress sweep used runpy.run_path on the test module and invoked TestAgainstARealBroker().test_refused_is_reachable_as_a_counter_after_backpressure() ten times per sys.setswitchinterval setting, stopping on any assertion failure.

```text
switch interval 1e-06s: 10/10 passed
switch interval 0.0001s: 10/10 passed
switch interval 0.005s: 10/10 passed
```
