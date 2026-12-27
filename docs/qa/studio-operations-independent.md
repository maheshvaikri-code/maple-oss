# Studio Operations independent G5 verification

QA Engineer • 2026-12-26 • Darwin, Python 3.12.16, pytest 9.2.0, private PostgreSQL and SQLite, Chrome. Synthetic data only.

**Focused local verdict — pass.** No new defects reproduced. Full regression, final build identification, independent security approval and remote qualification remain separate gates. No remote trial was attempted. The local outage exercise establishes no remote host or network result.

## Acceptance evidence

| Brief | Executed check | Result |
| --- | --- | --- |
| 1 | Management and directory boundary tests plus native operator walk | Passed operator scope, invalid authorization, admin separation and revoked access checks |
| 2 | Scoped PostgreSQL test, live Chrome walk and reader outage below | Passed empty workspace, real agent and run counts, unavailable, stale and recovered states |
| 3 | Ledger and browser tests plus boundary sweep below | Passed multi-producer links, ambiguous and missing parents, cycles, error filtering, missing and zero values, unsafe integers and tenant mismatches |
| 4 | Monitor retry, escalation, pruning and shutdown cases plus isolated reader exercise | Passed backoff, held incidents during incomplete evidence, independent sources and recovery |
| 5 | Ledger window and forecast tests plus browser sample | Passed empty and full slots, rounding, pruned history and 110 minute synthetic estimate |
| 6 | Private PostgreSQL login interruption | Local pass only. Fresh monitoring window and capped remote trial require separate evidence. |

## Executed results

Initial build aa8416c..6a95152. Commands and output excerpts follow. pytest-asyncio warned that asyncio_default_fixture_loop_scope is unset.

~~~text
python -m pytest -q -rs -p no:cacheprovider tests/test_studio_{monitor,telemetry}.py
============================== 23 passed in 5.00s ==============================
python -m pytest -o addopts='' -q -p no:cacheprovider tests/test_management_studio.py tests/test_directory_boundary.py
18 passed in 2.31s
~~~

For each row below a fresh private ledger received unique event identifiers with increasing timestamps and either one trace per event or one shared trace. Columns show input size, returned traces, trace list truncated, spans in newest trace and span list truncated.

~~~text
19 19 False 1 False
20 20 False 1 False
21 20 True 1 False
39 1 False 39 False
40 1 False 40 False
41 1 False 40 True
~~~

Using the shared test cluster fixture, Studio lab workspace and Observe fixture, sample once, disable observer login on that disposable cluster, sample again, restore login, wait 5.2 seconds and sample again. Output shows runtime, policy and Observe status, east policy counts, token count and incidents.

~~~text
['ok', 'ok', 'ok'] {'allowed': 16, 'denied': 2} 6120 [('observe.errors', 'warning')]
['unavailable', 'ok', 'ok'] {'allowed': 16, 'denied': 2} 6120 [('observe.errors', 'warning'), ('runtime.unavailable', 'warning')]
['recovered', 'ok', 'ok'] {'allowed': 16, 'denied': 2} 6120 [('observe.errors', 'warning'), ('runtime.unavailable', 'resolved')]
~~~

Recheck including the pruning regression on 6a95152 plus working diff identified by git diff | git hash-object --stdin as 2d2b51720354942b006b140d4112c626a98f0cc4.

~~~text
python -m pytest -o addopts='' -q -p no:cacheprovider tests/test_studio_{monitor,telemetry}.py tests/test_management_studio.py tests/test_directory_boundary.py
42 passed in 3.57s
node apps/maple-web/tests/studio-directory.mjs --native
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~

## Candidate recheck

**Focused local pass at b5fb548.** The same four Python files passed after the 298bdb4 pruning and polling fixes. The next commit b5fb548 only added the browser confirmation for discarding the synthetic draft. The native Chrome walk at b5fb548 exited 0 after checking partial coverage, a real automatic sample with an unsent draft, draft preservation and confirmed discard.

~~~text
python -m pytest -o addopts='' -q -p no:cacheprovider tests/test_studio_{monitor,telemetry}.py tests/test_management_studio.py tests/test_directory_boundary.py
42 passed in 3.54s
node apps/maple-web/tests/studio-directory.mjs --native
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
~~~
