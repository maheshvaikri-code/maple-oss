# G5 independent QA · request contracts

**PASS for the request-contract scope** at `a8c5d23` against `6281d75`. Python 3.12.16, local synthetic data and loopback only. Security sign-off is separate.

## Acceptance evidence

1. The parser corpus and five loopback fixtures rejected ambiguous lengths, malformed JSON, nested duplicate keys, non-finite numbers, invalid Unicode, deep values and non-object roots. Additional boundary checks below cover interrupted sends.
2. The field tests exercised all 29 enterprise routes, missing and additional fields, type checks and opaque values. The integration checks covered admission, reviewer binding, host authorization, local operation compatibility and custom gateway dispatch.
3. The loopback tests checked error status, absence of marker and token echoes, pending approvals, zero admissions or dispatches on rejection and success at the byte limit.
4. Reviewed the reference and operator instructions in `docs/request-contracts.md`. Executed the CI contract step locally and ran evidence checker regressions. No remote CI run.

## Commands and output

```sh
export PYTHONPATH=$PWD
python=/tmp/maple-durable-1223/env/bin/python
report=$(mktemp)
$python -m pytest -q -o addopts= --junitxml=$report tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py
$python tools/check_test_evidence.py contracts $report
```

```text
111 passed in 2.82s
contracts: 111 distinct passing tests
```

An initial broader collection with only the root on PYTHONPATH stopped with 16 Web import errors including `ModuleNotFoundError: No module named 'maple_bot'`. Used the paths from CONNECTED.md for the focused repeat. The whole repository suite falls outside this independent run.

```sh
PYTHONPATH="$PWD:$PWD/apps/maple-web:$PWD/apps/maple-bot/src" $python -m pytest -q -o addopts= tests/autonomy/test_server.py tests/autonomy/test_enterprise_server.py tests/designer/test_server.py apps/maple-web/tests/test_gateway.py tests/test_engineering_evidence.py tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py
```

```text
240 passed, 13 subtests passed in 43.62s
```

## Additional synthetic checks

Used an in-memory variant of test_request_boundary with both RunServers configured for 1 MiB. Padded the valid request to one byte below and exactly at each documented limit. Declared one byte over without sending the body and required immediate rejection. Sending the entire oversized body initially yielded `BrokenPipeError: [Errno 32] Broken pipe` on early close. Half-closed plaintext connections after sending valid JSON one byte shorter than declared and required 400. Separately tested decimal digit counts and JSON depth one below, at and one above each limit.

```text
length digits 6/10/12 and depth 32/64 ±1 OK
local -1 OK
enterprise -1 OK
designer -1 OK
web -1 OK
platform -1 OK
local 0 OK
enterprise 0 OK
designer 0 OK
web 0 OK
platform 0 OK
```

Closed the synthetic mTLS client immediately after sending a valid approval one byte short of the declared length. After server shutdown, printed approval status and audit count. The closed TLS connection precluded reading a response.

```text
pending 0
```

No product defect observed. No code edits or human interventions.

## Reassessment · 6281d75..1963102

**PASS for the request-contract scope.** Repeated both commands and the additional checks above. Bodyless resume and cancel preserved valid dispatch and rejected duplicate media headers. Plaintext truncation returned 400. The mTLS check declared 17 bytes with unsupported media and withheld the body, then closed a separate valid JSON request one byte short. Neither request changed the approval or entered the audit log.

```text
120 passed in 4.51s
contracts: 120 distinct passing tests
249 passed, 13 subtests passed in 46.53s
length digits 6/10/12 and depth 32/64 ±1 OK
local -1 OK
enterprise -1 OK
designer -1 OK
web -1 OK
platform -1 OK
local 0 OK
enterprise 0 OK
designer 0 OK
web 0 OK
platform 0 OK
mTLS missing body 400 elapsed 0.5
pending 0
```
