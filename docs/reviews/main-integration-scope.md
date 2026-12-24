# PR 28 · Project Reviewer · SIGN-OFF

I approve the scope of the branch integration from `b693e53` to
`f0f3907671ca6ea52dcc059f4aa54b0daad803d1`. The owner requested all
branches pushed and merged into main after successful CI. This vote
covers branch inclusion and conflict resolution. The Release Manager
must verify successful CI on the final candidate and record unanimous
council approval before merging. Preserve ancestry in the merge.

## Updated workflow and pull requests

The owner also requested removing Python 3.8 and 3.9 from the workflow
and opening PRs for waiting pushes. The supplied PR mapping is #29 for
NATS (`d7130c0`), #30 for runtime (`418cfb1`) and #28 for integration
(`f0f3907`). Both component tips are ancestors of the umbrella candidate.
The umbrella branch was ahead of origin at review time. Push the final
candidate and verify its checks before merging.

All three tips have identical `.github/workflows/ci.yml` content
(`60c7415fc263e6bc8788c8761549d8f55720e5b4`). Ubuntu runs 3.10–3.12,
Windows and macOS run 3.12. The package minimum remains 3.8. The updated
preflight test interprets simulated Linux paths consistently and checks
the exact tools probed. The NATS branch type fix already existed in the
runtime tree, so `91ec8a2` adds ancestry without changing files.

Focused local result, with a pytest-asyncio fixture scope warning

```text
$ .venv/bin/python -B -m pytest -p no:cacheprovider -o addopts= -q tests/test_python_matrix.py tests/test_site_preflight.py
.......................................                                  [100%]
39 passed in 0.06s
```

## Branch evidence

Local and origin-tracking refs at review time gave the following results.

```text
$ git for-each-ref --format='%(refname:short) %(objectname:short) %(upstream:trackshort)' refs/heads
feat/durable-runtime 418cfb1 =
fix/nats-agent-construction d7130c0 =
integration/maple-enterprise-20261224 f0f3907 >
main b693e53 =
qualification/enterprise-controls-20261224 34ed289 =
$ git branch -a --no-merged f0f3907 | wc -l
       0
$ git diff --shortstat origin/main..f0f3907
 572 files changed, 38946 insertions(+), 3791 deletions(-)
$ git diff --stat 7ea4dba 6145be5
 dev-requirements.in  |  7 ++++++
 dev-requirements.txt | 60 ++++++++++++++++++++++++++++++++++++++++++++++++++++
 requirements.in      |  6 ++++++
 requirements.txt     | 31 +++++++++++++++++++++++++++
 4 files changed, 104 insertions(+)
```

- Main already contains `ci/fix-workflows` at `a82562b`. The integrated
  history includes the NATS fix and durable runtime. Merge `ac6241b`
  incorporates the qualification branch while preserving the reviewed
  runtime tree, including current attribution.
- Merge `a07fe1f` incorporates `development` at `7ebcd1e` and retains
  the current README. The older change revised a throughput claim in a
  superseded section.
- Merge `6145be5` incorporates `automated/dependency-updates` at
  `a876fa3` with both input files intact and refreshed Python 3.11
  snapshots. Those four files were the entire change at that merge from the original runtime tip.

## Scope boundaries

The [changelog](../../CHANGELOG.md) tracks the runtime and licensing
changes. The [enterprise plan](../plans/enterprise-controls.md),
[review fixes](enterprise-controls.md) and [qualification evidence](../qa/enterprise-controls.md)
cover isolated recovery, rotation, workflow, custody, streams and rollback.
The prior hosted run covered only the qualification projection. It cannot
satisfy the current CI requirement.

The [owner's license decision](../briefs/apache-adoption.md) and
[archive checks](../qa/apache-adoption.md) account for the repository-wide
Apache changes. The [distribution limits](../releases/apache-adoption.md)
still apply. This integration does not authorize a tag, package publication,
production deployment or claims about customer environments.
