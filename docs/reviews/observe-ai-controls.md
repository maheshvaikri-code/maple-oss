# G4 review of Observe AI controls

Code Reviewer · 2026-12-28 · `9a816e59..0ee073e9` · **PASS after correction**

I reviewed the private journal, comparison logic, two command-line tools, tests, CI and documentation against the [brief](../briefs/observe-ai-controls.md), [plan](../plans/observe-ai-controls.md) and [ADR 250](../adr/250-observe-ai-controls.md). The scope matches the requested local controls. I checked exact arithmetic, transaction boundaries, replay, process cleanup, case coverage, event attribution, aggregate output and operator guidance.

## [BLOCKER] A damaged settlement can release a different request’s hold

Fixed in `c413b1c6`. The initial review returned `59c86fdd` to build for the following finding at `maple/observe/_spend.py:235–259`. The aggregate checksum covers counters. The binding covers the maximum and identity. Neither protects the nullable result that distinguishes a held reservation from a settled one. A single corrupted field makes a replay look like first settlement. With another hold outstanding, both counter decrements still satisfy SQL constraints. A third dispatch then succeeds despite the outstanding hold.

In a disposable private database with limit 20, I reserved `_model("one")` for 20 using the trial rates, settled it with zero input and output tokens, and reserved `_model("two")` for 20. I simulated corruption with `UPDATE reservations SET result=NULL WHERE result IS NOT NULL`, committed it, replayed the first receipt and reserved `_model("three")` for 20. Actual return values and snapshots from those five operations follow.

~~~text
True {'limit_nusd': 20, 'held_nusd': 20, 'spent_nusd': 0, 'available_nusd': 0, 'pending': 1, 'settled': 0, 'overages': 0}
True {'limit_nusd': 20, 'held_nusd': 0, 'spent_nusd': 0, 'available_nusd': 20, 'pending': 0, 'settled': 1, 'overages': 0}
True {'limit_nusd': 20, 'held_nusd': 20, 'spent_nusd': 0, 'available_nusd': 0, 'pending': 1, 'settled': 1, 'overages': 0}
True {'limit_nusd': 20, 'held_nusd': 0, 'spent_nusd': 0, 'available_nusd': 20, 'pending': 0, 'settled': 2, 'overages': 0}
True {'limit_nusd': 20, 'held_nusd': 20, 'spent_nusd': 0, 'available_nusd': 0, 'pending': 1, 'settled': 2, 'overages': 0}
~~~

Protect the reservation state including the null marker and binding with an independent integrity check, verify it before settlement, and update it atomically with the result. Add a regression that rejects the replay, preserves the second hold and denies the third reservation. This probe addresses accidental inconsistency in trusted storage. It assumes no hostile database owner.

## Focused verification

`git diff --check 9a816e59..59c86fdd` emitted no output. The existing tests passed despite the reproduction. The focused rerun emitted a pytest-asyncio configuration deprecation warning on stderr.

~~~text
$ python -m pytest -o addopts= -q tests/observe/test_{spend,quality}.py tests/test_observe_{ai_trial,release_check}.py
........................................................................ [ 86%]
...........                                                              [100%]
83 passed in 0.88s
~~~

## Re-review of c413b1c6

**G4 PASS.** The reservation checksum covers the scope, key, maximum, binding, request and nullable result. Both replay paths validate the accessed record, and settlement updates the result and checksum in the same transaction as the counters. A count mismatch also blocks access when a record is lost. The four added regression cases exercise damaged result, changed request and missing history, including a lost record with sufficient funds to repeat dispatch. The operating guide accurately scopes these checks to trusted storage.

I repeated the original 20-unit probe. The first receipt was rejected, the second hold stayed intact, and the third admission was denied. I compared database bytes after the simulated corruption and after both attempted operations.

~~~text
budget reservation mismatch {'limit_nusd': 20, 'held_nusd': 20, 'spent_nusd': 0, 'available_nusd': 0, 'pending': 1, 'settled': 1, 'overages': 0}
budget exhausted {'limit_nusd': 20, 'held_nusd': 20, 'spent_nusd': 0, 'available_nusd': 0, 'pending': 1, 'settled': 1, 'overages': 0}
unchanged True
~~~

`git diff --check 9a816e59..c413b1c6` emitted no output. The same pytest-asyncio warning appeared on stderr.

~~~text
$ python -m pytest -o addopts= -q tests/observe/test_{spend,quality}.py tests/test_observe_{ai_trial,release_check}.py
........................................................................ [ 82%]
...............                                                          [100%]
87 passed in 0.97s
~~~

## Final G4 sign-off at 0ee073e9

**PASS.** Lookup checks both the producer and event key and a separate unique digest scoped to the budget. A retry that finds conflicting identities fails before mutation. The two added tests change each key field separately after settlement and verify the reopened database remains byte-identical on refusal. I also changed only the identity digest of a pending reservation to `damaged` and retried with ample available funds.

~~~text
budget reservation mismatch {'limit_nusd': 20, 'held_nusd': 2, 'spent_nusd': 0, 'available_nusd': 18, 'pending': 1, 'settled': 0, 'overages': 0}
unchanged True
~~~

`git diff --check 9a816e59..0ee073e9` emitted no output. The pytest-asyncio warning remains.

~~~text
$ python -m pytest -o addopts= -q tests/observe/test_{spend,quality}.py tests/test_observe_{ai_trial,release_check}.py
........................................................................ [ 80%]
.................                                                        [100%]
89 passed in 0.67s
~~~
