# G5 QA decision for main integration

**PASS** · QA Engineer · 2026-12-24 · `49533f254bf607cdf021c389947f077a99b7a9d0`

This decision covers local integration against `7ea4dba`. The release manager
must verify hosted CI separately before merging. Security has a separate vote.

## Workflow and preflight recheck

The delta from `6145be5` to `49533f2` changed the CI matrix and two test
files. I parsed both workflow revisions and verified that all settings
outside the test matrix stayed identical. The owner requested removal of
Python 3.8 and 3.9 from CI. The package metadata remains unchanged.

```text
removed: [('macos-latest', '3.9'), ('ubuntu-latest', '3.8'), ('ubuntu-latest', '3.9'), ('windows-latest', '3.9')]
preserved: [('macos-latest', '3.12'), ('ubuntu-latest', '3.10'), ('ubuntu-latest', '3.11'), ('ubuntu-latest', '3.12'), ('windows-latest', '3.12')]
$ python -m pytest tests/test_{ci_workflows,durable_workflow,python_matrix,site_preflight}.py -q -o addopts= -p no:cacheprovider
57 passed in 0.21s
```

These macOS checks covered remote POSIX path handling and rejected tool
versions. The hosted Windows run remains required. The full regression
and snapshot evidence below was collected on `6145be5`.

## Branch coverage and dependency snapshots

`git branch -a --no-merged 6145be5 | wc -l` returned `0` for the local and
remote-tracking refs present during verification. `git diff --check 7ea4dba
6145be5` exited 0. The complete name-status diff was

```text
A	dev-requirements.in
A	dev-requirements.txt
A	requirements.in
A	requirements.txt
```

I matched each input to the appropriate pyproject.toml dependency group,
checked each pinned version against its input range, and checked duplicate
names across both files for conflicting versions. With CPython 3.11.18,
I resolved each input offline with uv using its corresponding snapshot as
constraints. The combined resolution also matched the sorted unique pins.

```text
requirements 5 matching inputs, 13 exact pins
dev-requirements 6 matching inputs, 22 exact pins
34 unique, non-conflicting pins
Resolved 34 packages in 2ms
combined snapshots match
```

Adding a contradictory `typing-extensions<4` constraint produced the expected
`error: No solution found when resolving dependencies`.

## Regression

I interrupted the first run after four broker cases attempted the default
endpoint without a NATS server. The connection logs showed
`Failed to connect to NATS: NoServersError`. I ran the entire suite again
with a private NATS 2.10.29 loopback server, PostgreSQL 17.12 on a private
Unix socket, and both MAPLE_TEST_POSTGRES and MAPLE_TEST_HARNESS_DRILL
enabled. This used the existing Python 3.12.16 environment, separate from
the 3.11 snapshot resolution above. All four broker cases passed.

```text
$ python -m pip check
No broken requirements found.
$ python -m pytest tests -q -o addopts= -p no:cacheprovider -rs --tb=short
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
3301 passed, 7 skipped, 5 subtests passed in 326.23s (0:05:26)
```
