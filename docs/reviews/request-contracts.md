# G4 code review · Request contracts · 2026-12-26

[ROLE: Code Reviewer] Reviewed `6281d75..a8c5d23` against the [brief](../briefs/request-contracts.md) and [plan](../plans/request-contracts.md).

**Verdict — Return to build**

| Severity | Location | Finding and required change | Resolution |
|---|---|---|---|
| BLOCKER | maple/autonomy/server.py:3122 | Local agent resume and cancel return from optional body validation before checking malformed headers or duplicate Content-Type when the length is absent or zero. A command can proceed despite ambiguous headers. Validate syntax and singleton media before accepting an empty request. Keep valid bodyless calls working and assert no dispatch on invalid headers. | Open |
| MAJOR | tests/test_request_contracts.py:82–145 | The shared corpus always sends exactly the declared length. A JSON syntax error cannot prove that listeners reject incomplete reads of otherwise valid JSON. Add a short-read regression with a complete object and a larger declared size. Verify no mutation, dispatch or successful enterprise admission. Account for TLS shutdown where a response cannot be read. | Open |

## Evidence

Reviewed the five listeners, shared decoder, field table against handler inputs, access checks, CI evidence requirements, documentation and changelog. The focused suite covers exact limits, invalid JSON, field restrictions, and gateway dispatch. It passed despite the optional-body gap.

```sh
export PYTHONPATH=$PWD
py=/tmp/maple-durable-1223/env/bin/python
report=$(mktemp)
$py -m pytest -q -o addopts= --junitxml="$report" tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py
$py tools/check_test_evidence.py contracts "$report"
```

```text
111 passed in 3.00s
contracts: 111 distinct passing tests
```

Direct handler check with synthetic headers, using the same interpreter

```python
from email import message_from_string
from maple.autonomy.server import _RequestHandler
from unittest.mock import Mock
for extra in ["Content-Type: application/json\nContent-Type: text/plain", "bad line"]:
    obj=Mock()
    obj.headers=message_from_string("Content-Length: 0\n"+extra+"\n\n")
    print(extra, 'defects', obj.headers.defects, 'return', _RequestHandler._validate_optional_body(obj), 'read calls',obj._read_body.call_count)
```

```text
Content-Type: application/json
Content-Type: text/plain defects [] return None read calls 0
bad line defects [MissingHeaderBodySeparatorDefect()] return None read calls 0
```

## G4 recheck · 6281d75..1963102

**Verdict — Pass**. Both initial findings are resolved at `1963102`. No open blockers or majors.

- **BLOCKER resolved**. The optional body path now validates supplied media and malformed headers before returning. Repeating the original two checks with a ValueError handler that prints the exception class and message produced the following output. Loopback tests cover absent and zero length for resume and cancel, including valid bodyless commands and no dispatch on conflicting media.
- **MAJOR resolved**. The automated corpus now sends a complete object one byte shorter than declared on all four plain HTTP listeners. It checks 400 and unchanged state or no dispatch. I separately exercised the enterprise Lab over loopback mTLS with the same short approval body and a client write half-close. A wrapper around the real response writer recorded the attempted status and signaled completion before I inspected the approval and audit log. The TLS case is manual evidence. I did not assert delivery of a response after TLS shutdown.

```text
InvalidMedia application/json required
ValueError malformed request headers
enterprise attempted status 400
approval pending admissions 0
```

Reran the focused pytest and evidence commands above, including the regression for a rejected request with an unsent body.

```text
120 passed in 5.03s
contracts: 120 distinct passing tests
```
