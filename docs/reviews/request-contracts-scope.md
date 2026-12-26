# Project review · Request contracts

**PASS for local candidate scope** at `6281d75..1963102`. [Brief](../briefs/request-contracts.md) · [Plan](../plans/request-contracts.md) · [ADR 221](../adr/221-request-contracts.md)

1. The shared parser and five adapters enforce framing, strict Unicode object decoding, finite values, unique keys, depth and host payload budgets. Rejected bytes can be drained separately for error delivery. Designer reads up to one extra byte and RunServer retains its existing 64 KiB discard allowance for small budgets. The [security recheck](../qa/request-contracts-security.md) records the deadline and remaining local timeout limitation.
2. The enterprise field table covers the 29 documented operations after actor binding and before final admission. Nested application data remains under domain validation. The local server and custom gateway retain their own operation handling. No added endpoints or dependencies appeared in the diff.
3. The five loopback cases exercise rejection, sanitized responses, unchanged approvals or no dispatch, enterprise admission and exact byte limits. The [G4 recheck](request-contracts.md) closed both original findings. Truncation over mTLS has manual evidence. Plain HTTP has automated coverage.
4. The workflow and evidence checker require all five named surfaces. README and CHANGELOG link to the [operator reference](../request-contracts.md). [Independent QA](../qa/request-contracts-independent.md) recorded 120 distinct contract passes and 249 broader focused passes with 13 subtests. Security signed off on this revision.

## Independent local run

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=$PWD /tmp/maple-durable-1223/env/bin/python -m pytest -p no:cacheprovider -q -o addopts= tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py tests/test_engineering_evidence.py
```

```text
153 passed in 8.23s
```

Pytest warned about the unset asyncio fixture loop scope. `git diff --check 6281d75..1963102` emitted no output.

G6 entry remains pending the consolidated full regression, browser, lint, format and type evidence and a clean committed tree. The review and QA reports were untracked at review time. This assessment covers local scope only.
