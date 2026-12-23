# Independent G5 QA · durable pilot

2026-12-23 · QA Engineer · base 407e6c8. Tested the worktree subsequently committed as 456351a. The runtime fingerprint from `shasum maple/durable/*.{py,sql} | shasum` was `8fb155a019b84d7599915d3fda5a00456270a12b` before and after the run. Local macOS arm64, Python 3.12.16, PostgreSQL 17.12, private Unix socket, dedicated maple_qa_1223 database. No external services.

## Acceptance evidence

| Brief | Execution | Verdict |
|---|---|---|
| A1 | Submitted each ticket twice with a Unicode key in separate processes. Asserted same receipt and IDEMPOTENCY_CONFLICT for changed payload. Exercised admission rollback and capacity in test_atomic_capacity_and_receipt_replay. | Pass for pilot |
| A2 | Independent submitter, approver and worker logins. Fresh worker after exit 86 retained classification and approval. Suite includes test_stale_completion_cannot_overwrite_reclaimed_task. | Pass |
| A3 | Ran examples.durable_ticket submit, work, CLI approve --apply, work --crash, waited 1.1 s, then work with the same SQLite ledger. Queried calls, updates and ordered history. | Pass |
| A4 | Suite exercised rejection, revocation, expiry and competing decisions. Opaque status showed uncertain post, agent, generation, task ID and revision 8. History ended in recovery_stopped. The initial missing action was fixed and verified below. | Pass |
| A5 | No broker present. Tested unavailable database name, receipt count and recovery. This does not exercise a live broker restart, database restart, restore or drain. | Partial |
| A6 | Ran both synthetic workflows without hosted dependencies. Existing transports and clean wheel install are outside this independent run. | Partial |

Observed output for A3, with each pair ordered as calls then updates

```text
keyed succeeded (2, 1) ['accepted', 'queued', 'claimed', 'completed', 'awaiting_approval', 'approve', 'claimed', 'claimed', 'completed', 'succeeded']
opaque needs_reconciliation (1, 1) ['accepted', 'queued', 'claimed', 'completed', 'awaiting_approval', 'approve', 'claimed', 'recovery_stopped']
```

A5 connection failure and recovery with one submission key

```text
unavailable DATABASE_UNAVAILABLE
rows before recovery 0
recovered identical True
```

## Regression and boundaries

With MAPLE_TEST_POSTGRES=1 and MAPLE_PG_* set to the private lab

```text
$ python -m pytest -q -p no:cacheprovider tests/durable tests/test_durable_workflow.py
============================= 127 passed in 13.23s =============================
```

pytest-asyncio warned about an unset asyncio_default_fixture_loop_scope. No observed flake. Empty and blank keys failed. Keys of 199 and 200 characters succeeded and 201 failed. JSON strings totaling 65535 and 65536 bytes succeeded and 65537 failed. U+0000 was rejected.

## Findings returned to G3

1. Medium. Submit a key containing a lone surrogate such as `"foo\ud800"`. Observed `UnicodeEncodeError 'utf-8' codec can't encode character '\ud800' in position 3: surrogates not allowed`. A NUL-containing key produced `DurableError DATABASE_ERROR`. Validate text before binding and cover stable error codes.
2. Low. Submit the valid six-character literal `r"\u0000"` as a payload. Observed `DurableError INVALID_JSON`. Distinguish literal text from a NUL character in a regression.
3. Medium. A4 requires operator guidance. Show how to verify an uncertain action before resolving it and guard against a blind retry.

## Reverification

Rechecked all three findings against the corrected runtime at 9860b6c, fingerprint `faac053fdcee5de46ca065d82037e70222b0a629`. The new test_postgres_text_boundaries checks the literal survives delivery to the handler, invalid keys and status identifiers fail predictably, and the uncertain state discourages retry. Independently repeated both malformed key submissions, submitted the literal and requested status for the original opaque ticket after schema refresh.

```text
INVALID_KEY
INVALID_KEY
literal 1
Check provider records against task_id. Resolve only verified success. Do not retry.

$ python -m pytest -q --no-cov -p no:cacheprovider tests/durable tests/test_durable_workflow.py
============================= 132 passed in 11.27s =============================
```

**QA verdict** — Pass for the local recovery pilot. All three findings closed after one correction cycle. A5 and A6 remain partial in this independent run. Full release qualification and security sign-off are separate.
