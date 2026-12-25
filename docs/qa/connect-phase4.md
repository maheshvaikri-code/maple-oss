# Data connector qualification · 25 December 2026

[Brief](../briefs/connect-phase4.md) · [Plan](../plans/connect-phase4.md) · [Review](../reviews/connect-phase4.md) · [Guide](../connect-phase4.md)

## Work history

From 2dfa018 on feat/maple-connect, 10852c9 recorded the brief and architecture. Three parallel implementations added 14 storage profiles (0212e02), 15 cloud profiles (80c407e) and 15 database/search profiles (cad6943). 5a152fc integrated the gateway, operator guide, CLI, five DB-API catalogs and one S3 reader. 5c51af5 constrained decimal input for GCS.

The original 101 projection tests and 64 integration cases passed. The additional GCS test reproduced an accepted 20-digit zero-padded value. After bounding the input before numeric conversion, storage passed all 27 tests.

```text
FAILED tests/connect/test_data_storage.py::test_metageneration_is_decimal_string[00000000000000000001]
1 failed, 26 passed in 0.04s
27 passed in 0.03s
```

## Disposable PostgreSQL

On macOS, PostgreSQL 17.12 listened only on a private Unix socket. A synthetic schema contained widgets with id, label and quantity and a second table named ungranted. The maple_reader role had default_transaction_read_only enabled, a three-second statement timeout, schema usage and column SELECT on only id and label of widgets. A pg8000 connection factory used a four-second timeout and that role. A temporary SQLite audit recorded the calls.

The installed wheel counted the visible columns. The catalog exposed no match for the hidden table, and the gateway rejected the other tenant. Audit entries below are newest first for lab. The database was stopped after each trial.

```text
{'column_count': 2}
lab hidden failed
other partial denied
['failed', 'start', 'success', 'start']
```

## Offline verification

Python 3.12 ran the guide and tests/connect from source and from a fresh installation of the wheel built from the tracked archive at 5c51af5. Only the staged package version changed. A Python audit hook blocked non-loopback DNS and connections in these runs. HTTPS tests used synthetic replies with the standard HTTP serializer. S3 signature acceptance and expiration are provider responsibilities. MySQL, SQL Server, Oracle and Snowflake used DB-API doubles. No live partner requests or customer credentials.

Selected output in order from the source run, staged build, installed run, checksum and broader checks. The counts overlap.

```text
525 passed in 0.87s
Successfully built maple_oss-2.3.0.dev0+connect.5c51af5-py3-none-any.whl
All guide examples passed
525 passed in 0.93s
3bf56e84b015b043d1c01a412d52b6fa19c56028bb2132241ee17a0b34ea4ad3  maple_oss-2.3.0.dev0+connect.5c51af5-py3-none-any.whl
1389 passed in 52.77s
Success: no issues found in 192 source files
No broken requirements found.
```

The broader run selected tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. Black, isort and mypy checked maple and tests/connect. Flake8 checked maple. pip check verified installed dependency consistency. The existing pytest-asyncio fixture loop scope warning remains. The complete repository matrix, online dependency audit and live qualification remain outside the preview.
