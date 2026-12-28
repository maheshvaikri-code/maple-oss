# Independent QA · Connect qualification

**Focused offline verdict — PASS.** QA Engineer, 2026-12-28. Tested `5c3faf00..aa1bdee0c1a2bbab11ce39a7e00e75cbd9d36ae7` on Darwin arm64, Python 3.12.16, against the brief, implementation contract and ADR 251. No defects reproduced. Full regression, security sign-off and hosted installed-wheel execution remain separate gates. Docker was unavailable here.

## Final recheck at aa1bdee0

The supervisor now writes receipt bytes directly. The expanded suite includes the new UTF-16 regression test and emitted the same pytest-asyncio warning. Independent source invocations with three PYTHONIOENCODING values returned identical bytes and empty stderr.

```text
$ PYTHONDONTWRITEBYTECODE=1 python -B -m pytest -p no:cacheprovider -o addopts= -q tests/test_connect_{probe,qualification,installation}.py tests/test_enterprise_delivery.py
...............................................................          [100%]
63 passed in 2.68s
utf-16 0 b'{"checks":9,"connectors":3,"passed":true}\n' b''
utf-32 0 b'{"checks":9,"connectors":3,"passed":true}\n' b''
utf-8-sig 0 b'{"checks":9,"connectors":3,"passed":true}\n' b''
```

## Initial checks at d3a99aef

```text
$ bash -n tests/installation/qualify.sh && python -B -m tools.connect_qualification
{"checks":9,"connectors":3,"passed":true}
$ python -B -m pytest -p no:cacheprovider -o addopts= -q tests/test_connect_{probe,qualification,installation}.py
....................................                                     [100%]
36 passed in 2.44s
$ python -B -m pytest -p no:cacheprovider -o addopts= -q tests/test_connect_{probe,qualification,installation}.py tests/test_enterprise_delivery.py
..............................................................           [100%]
62 passed in 2.17s
```

Both runs emitted the pytest-asyncio deprecation warning for unset `asyncio_default_fixture_loop_scope`. The second run includes the first suite.

| Criterion | Executed evidence | Result |
| --- | --- | --- |
| Typed hit, case-sensitive miss and malformed refusal | Real CSV, JSON and SQLite workers. Injected declaration, type, miss, error, write and malformed acceptance drift in probe tests | Pass |
| Isolation and redaction | Fresh cwd, session, stdin, environment and descriptor checks. Unsafe and populated directories, excessive output, stderr, nonzero exits and timeouts with pipes open and closed | Pass |
| Pure declarations | Called certify with all three handlers replaced by functions raising AssertionError on invocation. Received canonical declarations without error | Pass |
| Hosted restrictions and strict comparison | Checked image inputs, flags and retained Kubernetes comparison. Exercised Bash comparison with six simulated outcomes | Pass locally. Hosted execution pending |

## Additional adversarial checks

Four concurrent module invocations, in input order, used no arguments twice, one Unicode argument and one empty argument. Captured exit status, stdout and stderr follow.

```text
(0, b'{"checks":9,"connectors":3,"passed":true}\n', b'')
(0, b'{"checks":9,"connectors":3,"passed":true}\n', b'')
(1, b'', b'Connect qualification failed\n')
(1, b'', b'Connect qualification failed\n')
```

Synthetic children wrote one byte per system call to the supervisor verifier. Tested a missing newline, exact catalog receipt, appended NUL and duplicate receipt. Byte count and acceptance follow.

```text
17 False
18 True
19 False
36 False
```
