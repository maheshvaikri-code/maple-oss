# Independent G5 QA · Agents 113–126 · c25a97e7

**Focused QA verdict — pass** on macOS with Python 3.12.16. No product defects reproduced. Full regression and security sign-off belong to the separate lead and security reports. Retest any changed candidate.

Ran `PYTHONPATH=.:apps/maple-web .venv/bin/python -m pytest -q tests/test_agents_*.py apps/maple-web/tests/test_agent_lab.py` twice, second run with `--no-cov`. The pytest-asyncio plugin warned about an unset default fixture loop scope.

```text
============================== 70 passed in 4.26s ==============================
============================== 70 passed in 0.36s ==============================
```

| Phases | Executed checks | Outcome |
| --- | --- | --- |
| 113–114, 116–117, 122, 125 | Runtime tests for reuse, explicit aliases, tool arguments, denial, typed retries and quota accounting | 24 passed |
| 115, 118–120 | Context tests for rollback, ingestion, ranking, reopening and isolation | 22 passed |
| 121, 123 | Composition tests for ordering, routes, patterns, failure and bounds | 9 passed |
| 124 | Agent lab tests and authenticated Chrome run | 2 passed and browser completed |
| 126 | Integration matrix, concurrent synthetic previews and recovery | 13 passed |

Ran `PYTHONPATH=. .venv/bin/python apps/maple-web/agent_lab.py --check` with MAPLE_AGENT_SHOTS in temporary storage. Inspected preview screenshots at 1280, 1440, 360 and 200% CSS zoom in both themes plus loading and failure. Controls and output stayed visible.

```text
26 design references verified
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```

Additional offline probes used multibyte memory values, single-source text, one-chunk records and identity stages. The first two sizes succeeded for each limit. Retention with 1,024-byte events showed the oldest and newest match counts below.

```text
bytes 1023 ok
bytes 1024 ok
bytes 1025 ValueError Expected nonblank text within 1024 bytes
text 65535 ok
text 65536 ok
text 65537 ValueError Expected nonblank text within 65536 bytes
records 99 ok
records 100 ok
records 101 ValueError Could not complete document ingestion
serial 31 ok
serial 32 ok
serial 33 ValueError expected 1 to 32 callable stages
parallel 7 ok
parallel 8 ok
parallel 9 ValueError composition exceeds call, worker or nesting limit
depth 7 ok
depth 8 ok
depth 9 ValueError composition exceeds call, worker or nesting limit
63 1 0
64 1 0
65 0 1
```

The local venv lacked setuptools. Used the existing local wheel whose five agents modules matched the candidate byte for byte. Installed with pip --no-index --no-deps into temporary storage. Discarded an initial checkout import and duplicate-test collection errors. Used Python -I with the installed directory first on sys.path and explicit test files. Timed ten sequential passes over all nine synthetic previews with perf_counter, excluding HTTP and Chrome.

```text
/private/var/folders/zv/xd477xj1197538rt1bhn8f7m0000gn/T/tmp.FDZjb2j8pq/lib/maple/agents/__init__.py
n=90 median=0.072 ms max=0.780 ms
68 passed in 0.09s
```

## Focused retest · b5724a15

**Pass** for the SDK, standalone Studio HTTP tests and local Chrome. Checked HEAD and confirmed no working differences in the tested paths. New regression tests cover trailing whitespace, full memory after reopening and JSON depth. The existing pytest-asyncio configuration warning remains. The wheel timings above apply only to c25a97e7.

```text
$ .venv/bin/python -m tools.design_references
26 design references verified
$ .venv/bin/python -m pytest -q --no-cov tests/test_agents_*.py
============================== 71 passed in 0.18s ==============================
$ PYTHONPATH=.:apps/maple-web .venv/bin/python -m pytest -q --no-cov apps/maple-web/tests/test_agent_lab.py
============================== 2 passed in 0.35s ===============================
$ MAPLE_AGENT_SHOTS=$shots PYTHONPATH=. .venv/bin/python apps/maple-web/agent_lab.py --check
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
```

Inspected ten fresh preview screenshots from an isolated temporary directory. The selected plan step and output remained visible in both themes at 1280, 1440, 360 and 200% CSS zoom. Loading and failure displayed distinct status text.
