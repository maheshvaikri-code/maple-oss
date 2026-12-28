# Independent G5 QA for enterprise phases 30–45

**PASS for local qualification at b2662f4** on macOS with Python 3.12.16. Reviewed the increment from d0a4773 against the brief and plan. No blocking finding in the focused checks. The full suite, browser profiles, security verdict and hosted CI require separate evidence. No release, production, comparative performance or endurance sign-off.

## Regression and failure paths

Ran the new Python modules first, then included the existing Studio submission suite. Both runs emitted the pytest-asyncio warning about the unset default fixture loop scope.

~~~text
$ python -m pytest -q tests/test_enterprise_{acceptance,delivery,lifecycle,quality}.py tests/test_studio_receipts.py
============================== 59 passed in 3.05s ==============================
$ python -m pytest -o addopts="" -q tests/test_enterprise_{acceptance,delivery,lifecycle,quality}.py tests/test_studio_{submissions,receipts}.py
71 passed in 0.15s
~~~

The passing cases cover rejection of foreign scopes and duplicate decisions, archive permissions, failure before and after publication, restart without restored authority, concurrent timer claims, corrupt snapshots, connector and installation drift, unsupported graphs, scoped retrieval, replay drift, simulated budget exhaustion and suppression of error payloads.

## Independent boundary probes

Invoked the acceptance CLI in fresh subprocesses. Each row gives the iterations argument, exit code and presence of stdout. For successful runs I decoded the JSON and asserted four checks with the requested completion counts, a passing result and release readiness false.

~~~text
-1 2 False
0 2 False
1 0 True
2 0 True
99 0 True
100 0 True
101 2 False
☃ 2 False
~~~

Exercised linear graph migration, prompt-v2 budgets and a full controller of 64 timers with 64-character IDs due at tick 2147483647. Restored before claiming, checked each early claim returned None and each due claim returned v1, then restored completed checkpoints.

~~~text
nodes 31 accepted
nodes 32 accepted
nodes 33 rejected
budget 59 rejected
budget 60 accepted
budget 61 accepted
budget 63 accepted
budget 64 accepted
budget 65 rejected
completed and restored 64
~~~

The upper-bound run of `python -m tools.enterprise_acceptance --iterations 100` ended with this excerpt.

~~~text
  "iterations": 100,
  "passed": true,
  "release_ready": false,
  "schema": "maple.local.qualification/1"
}
~~~
