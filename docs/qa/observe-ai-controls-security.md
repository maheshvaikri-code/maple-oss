# Observe AI controls · G5 security review

**PASS for local G5 security at 0ee073e9.** The original veto is lifted. The hosted durable dependency audit must pass before merge.

## Identity recheck at 0ee073e9

The lookup now searches by both primary key and a unique scope-bound identity digest. It requires a single consistent row when either matches. The runtime uses bound SQL parameters. Two tests mutate settled keys with fixed test literals. Independently, I changed each identity field separately in a disposable journal with a pending hold of 10 and enough funds for a duplicate. I reopened the budget, attempted reservation replay and settlement, and compared bytes and totals. The same focused tests, outgoing scan and spend module Bandit check were repeated.

~~~text
producer reserve and settle rejected, unchanged bytes and totals
event_id reserve and settle rejected, unchanged bytes and totals
identity_hash reserve and settle rejected, unchanged bytes and totals
Secret scan clean across 10 commit(s).
89 passed in 0.60s
$ python -m bandit maple/observe/_spend.py
Test results:
	No issues identified.
~~~

The asyncio warning persisted. This delta changes no dependencies. The digest guards against individual field damage within the trusted storage boundary.

## Recheck at c413b1c6

The transaction now checks the reservation count against aggregate totals. Both reservation replay and settlement validate a checksum covering scope, identity, original request, binding, maximum and result on lookup. The result and checksum change in the same transaction. The operator guide distinguishes these checks from protection against malicious writes or rollback. No dependency changes.

I repeated the original two-hold reproduction with the same nonzero receipt, including the NULL mutation. The transaction rejected the receipt and preserved the other request's hold. I compared the journal bytes immediately after the mutation and after rejection.

~~~text
before {'limit_nusd': 20, 'held_nusd': 10, 'spent_nusd': 5, 'available_nusd': 5, 'pending': 1, 'settled': 1, 'overages': 0}
settlement rejected budget reservation mismatch
after {'limit_nusd': 20, 'held_nusd': 10, 'spent_nusd': 5, 'available_nusd': 5, 'pending': 1, 'settled': 1, 'overages': 0}
unchanged bytes and totals
~~~

Repeated the outgoing scan and four focused test files listed below, including regressions for missing history, changed request and lost result. The same asyncio configuration warning appeared.

~~~text
Secret scan clean across 9 commit(s).
87 passed in 1.08s
$ python -m bandit maple/observe/_spend.py
Test results:
	No issues identified.
~~~

## Initial decision

**VETO at 59c86fdd.** Reviewed 9a816e59..59c86fdd against the brief, implementation plan and ADR 250. Scope is trusted local POSIX storage and offline signed evidence.

## High · A damaged settlement can consume another request's hold

In `maple/observe/_spend.py`, settlement treats a NULL result as pending. The metadata checksum and request binding both remain valid if a stored result is lost. I created two reservations of 10 each in a disposable journal with a limit of 20, settled the first for 5, set only its result to NULL with SQLite and replayed its original receipt. The second request was still outstanding. Observed output follows.

~~~text
before {'limit_nusd': 20, 'held_nusd': 10, 'spent_nusd': 5, 'available_nusd': 5, 'pending': 1, 'settled': 1, 'overages': 0}
settlement replay True
after {'limit_nusd': 20, 'held_nusd': 0, 'spent_nusd': 10, 'available_nusd': 10, 'pending': 0, 'settled': 2, 'overages': 0}
~~~

Reject an inconsistent settlement record before updating balances. Add a regression with a second live hold and verify unchanged totals after rejection. A local checksum may detect accidental damage. The operator still controls file integrity and must prevent replacement or rollback.

## Other boundaries

- Admission checks a private file, uses bounded lock waits and binds SQL parameters inside a write transaction. The host supplies stable paths, opaque identifiers, authenticated usage and provider limits.
- The release checker reads private bounded files and authenticates Observe batches before decoding. It checks origin, declared identities, case coverage, traces and per-case thresholds. Aggregate output cannot establish the honesty of the producer or freshness of a reused release ID.
- Bandit reported B404 and B603 at `tools/observe_ai_trial.py` lines 10 and 69. The trial invokes the current Python interpreter with a constant script and separate arguments for a temporary path and fixture trace. It uses no shell. Workers have a shared deadline and cleanup callbacks. Both low findings are accounted for by the required process race.

## Local evidence

~~~text
$ python tools/check_secrets.py --base "$(git rev-parse 9a816e59)"
Secret scan clean across 8 commit(s).
$ python -m pip check
No broken requirements found.
$ python -m pytest -o addopts= -q tests/observe/test_spend.py tests/observe/test_quality.py tests/test_observe_release_check.py tests/test_observe_ai_trial.py
83 passed in 0.99s
~~~

Pytest also emitted the existing pytest-asyncio warning about unset fixture loop scope. Bandit severity excerpt for the four runtime files follows.

~~~text
	Total issues (by severity):
		Undefined: 0
		Low: 2
		Medium: 0
		High: 0
~~~

Applied the repository secret matcher to changed working files, inspected absolute runtime imports using Python AST and checked changed dependency files.

~~~text
Changed files scanned: 17 secret matches: 0
Non-stdlib runtime import roots: ['maple']
Changed manifests: []
~~~

No dependency additions. The local environment lacks pip-audit and this review is offline. The hosted durable dependency audit remains a promotion condition. The local pip check only verifies requirement consistency.
