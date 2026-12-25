# MAPLE Observe integration · 24 December 2026

Local development on macOS arm64. Final implementation 0b05a9d. Compare [scope](../reviews/maple-observe-scope.md), [code review](../reviews/maple-observe.md), [QA](maple-observe.md), [security](maple-observe-security.md) and the [operator guide](../observe.md).

## Integration history

Focused modules passed. Initial full collection then found the same test_cli module name under durable and Observe. Isolated Observe test discovery in b518092. The first full run started on that tree. Separate review probes reproduced sparse-sample and truncated-database failures. Each failed before correction and passed afterward. Independent code, QA and security reviewers verified the fixes in 93e6b95 and 0b05a9d.

## Local matrix

Ran the 104 Observe tests plus the 48 Bot tests with `python -m pytest -o addopts= tests/observe tests/test_bot_*.py -q --tb=short`. CPython 3.10, 3.11 and 3.12 respectively produced

```text
152 passed, 1 warning in 12.54s
152 passed in 7.83s
152 passed in 9.17s
```

Pytest reported an unknown asyncio_mode option in the 3.10 environment without the plugin. Other environments emitted an asyncio fixture-scope deprecation warning. A supplemental Core compatibility run on Python 3.8 omitted the Bot integration requiring Python 3.10+. It reported a cryptography deprecation warning and `103 passed, 1 deselected, 1 warning in 7.18s`. Hosted matrices remain unchanged.

Black, isort, flake8 with repository settings and strict mypy with silent imported-module checks covered Observe, tests and the Bot entry point. Output excerpts

```text
17 files would be left unchanged.
Success: no issues found in 17 source files
```

## Clean-install verification

Built Core and Bot wheels, checked them in an isolated environment, ran the guide examples and repeated installation using copies of the two wheels in a new directory. The signed transfer imported all 48 synthetic observations exactly once, the backup reproduced the model report and the 500 bp comparison caught the drop from 98% to 85%. Bot recorded only a lookup event. Two real Core evaluation harness cases passed against the sample Bot including a deliberate abstention. Output excerpts

```text
All installed packages are compatible
{"exported": 48}
{"added": 48}
{"added": 0}
['quality_drop']
2 10000 []
```

## Signed replay drill

One machine, four synthetic producer identities each with a separate temporary key, 20 batches of 500 observations in total. Each record used 50 input tokens including 5 cached and 10 completion tokens. Synthetic rates in nanoUSD were 20 input, 10 cached, 60 output. Reopened the database and replayed all batches in reverse order. One local measurement includes generation and signing. It establishes no service-level guarantee.

```text
accepted 10000 seconds 0.332 size 5619712
replayed additions 0
count 10000 producer groups 4 cost_nusd 15500000 read and report seconds 0.087
```

The separate 100,000-event ledger exercise rejected over-capacity writes. Window reads used the timestamp index. No external infrastructure, credentials, live provider invoicing, hosted CI, production or endurance qualification was used for Observe.

## Final regression

Used Python 3.12 with an isolated PostgreSQL socket, loopback NATS, opt-in harness drills and `python -m pytest tests -q -o addopts= -rs --tb=short`. The first run began before the last two fixes. Reran the entire checkout after corrections. Only documentation changed after 0b05a9d.

```text
3452 passed, 7 skipped, 5 subtests passed in 327.78s (0:05:27)
3454 passed, 7 skipped, 5 subtests passed in 327.79s (0:05:27)
```

Two skips required an absent NATS driver, two applied to transports without security-policy enforcement and three required optional protobuf. No Bot or Observe checks skipped on Python 3.12. Test services stopped. The [scope review](../reviews/maple-observe-scope.md) condition is satisfied for the local preview only.
