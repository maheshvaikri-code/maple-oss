# Independent G5 QA for Observe AI controls

## Decision for 0ee073e9

**PASS for targeted verification** · Darwin arm64 · Python 3.12.16. The duplicate dispatch finding below is resolved. Both original reproductions now have regression coverage in test_lost_identity_cannot_authorize_new_dispatch. The focused suite passed twice with the same pytest-asyncio deprecation warning. Full regression and security sign-off remain separate.

```text
$ pytest -o addopts= -q tests/observe/test_{quality,spend}.py tests/test_observe_{ai_trial,release_check}.py
89 passed in 0.61s
89 passed in 0.62s
```

I repeated the 50-unit reproduction below on pending and settled reservations and separately damaged the identity hash. Each original reservation retry and settlement attempt raised ValueError with budget reservation mismatch. I compared the database bytes before and after each rejected operation.

```text
settled False event_id='ond' reserve and settle rejected, bytes unchanged
settled False producer='q' reserve and settle rejected, bytes unchanged
settled False identity_hash='broken' reserve and settle rejected, bytes unchanged
settled True event_id='ond' reserve and settle rejected, bytes unchanged
settled True producer='q' reserve and settle rejected, bytes unchanged
settled True identity_hash='broken' reserve and settle rejected, bytes unchanged
```

## Recheck of c413b1c6

**FAIL · return to G3**. A damaged lookup key permits duplicate dispatch of a settled request. The four new regression cases passed. The offline trial still admitted one worker and blocked the regressed candidate.

```text
$ pytest -o addopts= -q tests/observe/test_{quality,spend}.py tests/test_observe_{ai_trial,release_check}.py
87 passed in 0.92s
```

### High severity · replay after accidental key damage

For each case use a fresh private database from tests/observe/test_spend.py. Reserve REQUEST with CARD and maximum_nusd=50, then settle BILLED. Commit one SQLite UPDATE reservations SET expression from the first column below, reopen and repeat the original reservation. The two changes to identity each flip one bit in one character. No other fields or checksums were changed.

```text
result=NULL ValueError budget reservation mismatch
checksum='broken' ValueError budget reservation mismatch
event_id='ond' original request replay True {'limit_nusd': 100, 'held_nusd': 50, 'spent_nusd': 19, 'available_nusd': 31, 'pending': 1, 'settled': 1, 'overages': 0}
producer='q' original request replay True {'limit_nusd': 100, 'held_nusd': 50, 'spent_nusd': 19, 'available_nusd': 31, 'pending': 1, 'settled': 1, 'overages': 0}
```

The original request must never receive a second admission under ADR 250. Counts still agree and the original lookup finds no row to validate. Add regression coverage for both identity columns and verify the original request is refused without changing funds.

## Initial candidate

**PASS for targeted verification** · 9a816e59..59c86fdd · Darwin arm64 · Python 3.12.16

The focused suite passed twice without changes. Both runs emitted the pytest-asyncio deprecation warning for unset asyncio_default_fixture_loop_scope. Full regression and security review are separate gates. No provider, remote service or soak was exercised.

```text
$ pytest -o addopts= -q tests/observe/test_{quality,spend}.py tests/test_observe_{ai_trial,release_check}.py
83 passed in 0.98s
$ pytest -o addopts= -q tests/observe/test_{quality,spend}.py tests/test_observe_{ai_trial,release_check}.py
83 passed in 0.85s
```

The spend tests exercised concurrent admission and settlement, rejected identities, path permissions, corruption, interrupted transactions and integer overflow boundaries. The comparison tests exercised missing, repeated, foreign, mismatched and malformed evidence, error statuses and exact thresholds. The trial tests covered worker timeouts and cleanup, unsupported hosts and redaction. Signed export tests checked origin, signatures, missing and extra evidence, release binding, permissions and policy exit codes.

## Offline rehearsal

Two competing workers obtained one hold. Reopening retained that hold. Settlement returned one unit. A single regression blocked the second candidate.

```text
$ python -m tools.observe_ai_trial
{"admitted": 1, "candidate": {"baseline_cost_nusd": 38, "candidate_cost_nusd": 38, "cases": 2, "failed_cases": 0, "minimum_candidate_bp": 8100, "over_budget": false, "passed": true, "worst_drop_bp": 50}, "regression": {"baseline_cost_nusd": 38, "candidate_cost_nusd": 38, "cases": 2, "failed_cases": 1, "minimum_candidate_bp": 8100, "over_budget": false, "passed": false, "worst_drop_bp": 900}, "reopened": {"available_nusd": 0, "held_nusd": 20, "limit_nusd": 20, "overages": 0, "pending": 1, "settled": 0, "spent_nusd": 0}, "settled": {"available_nusd": 1, "held_nusd": 0, "limit_nusd": 20, "overages": 0, "pending": 0, "settled": 1, "spent_nusd": 19}, "workers": 2}
```

## Independent probes

A child process reserved 18 using the spend test fixture and called os._exit(0) immediately. The parent reopened the private file, retried the reservation, submitted BILLED twice and attempted another one-unit admission.

```text
abrupt exit {'limit_nusd': 100, 'held_nusd': 18, 'spent_nusd': 0, 'available_nusd': 82, 'pending': 1, 'settled': 0, 'overages': 0}
replay False
settle, replay True False {'limit_nusd': 100, 'held_nusd': 0, 'spent_nusd': 19, 'available_nusd': 0, 'pending': 0, 'settled': 1, 'overages': 1}
after overage ValueError
```

Both quality test runs used identical perfect scores, a 10000 basis point floor, zero allowed drop and a cap of 17 units per case.

```text
1 {'passed': True, 'cases': 1, 'failed_cases': 0, 'baseline_cost_nusd': 17, 'candidate_cost_nusd': 17, 'minimum_candidate_bp': 10000, 'worst_drop_bp': 0, 'over_budget': False}
9999 {'passed': True, 'cases': 9999, 'failed_cases': 0, 'baseline_cost_nusd': 169983, 'candidate_cost_nusd': 169983, 'minimum_candidate_bp': 10000, 'worst_drop_bp': 0, 'over_budget': False}
10000 {'passed': True, 'cases': 10000, 'failed_cases': 0, 'baseline_cost_nusd': 170000, 'candidate_cost_nusd': 170000, 'minimum_candidate_bp': 10000, 'worst_drop_bp': 0, 'over_budget': False}
10001 ValueError
```

The signed release CLI ran as a subprocess against generated batches at 499 and 500 cases. Declaring a 501st case against the 500-case files failed closed. Columns show declared count, exit code, stdout and stderr.

```text
499 0 {"baseline_cost_nusd": 2495, "candidate_cost_nusd": 2495, "cases": 499, "failed_cases": 0, "minimum_candidate_bp": 9500, "over_budget": false, "passed": true, "worst_drop_bp": 0}
500 0 {"baseline_cost_nusd": 2500, "candidate_cost_nusd": 2500, "cases": 500, "failed_cases": 0, "minimum_candidate_bp": 9500, "over_budget": false, "passed": true, "worst_drop_bp": 0}
501 1  Release evidence rejected.
```

No defects observed in these checks.
