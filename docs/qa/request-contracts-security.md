# G5 security review · HTTP request contracts

[ROLE: Security Reviewer] · 2026-12-26 · [Brief](../briefs/request-contracts.md) · `6281d75..a8c5d23`

**Return to G3.** Local agent resume and cancel can reach the registry with malformed headers or duplicate Content-Type when Content-Length is zero or absent. The early return in `_validate_optional_body` skips the shared header checks. Validate header syntax and media cardinality on that branch and cover no-dispatch and legitimate empty requests. See the independent [G4 demonstration](../reviews/request-contracts.md).

## Boundary review

- Malformed commands could mutate workflow state, spoof an actor or expose input in a response. The shared decoder checks UTF-8, duplicate keys, finite numbers and depth. The five listeners bound JSON reads and retain host dispatch, session and origin controls. The negative corpus checks rejection, private markers and no mutation or successful enterprise admission.
- Enterprise verifies credentials and policy before reading, binds the reviewer, validates top-level fields and checks credentials and policy again before dispatch. Domain validators still own nested payloads. The field table confers no permission.
- No new dynamic code, shell, SQL, unsafe loaders, path interpolation from HTTP input, TLS exception or credential logging. The CI checker reads local pytest evidence. The gateway test imports a fixed repository file.
- Local RunServer has no explicit socket timeout. Its rejected-body drain is byte bounded but may wait on a stalled sender. The existing oversize drain allows up to 64 KiB even for smaller configured limits. Limit rejection reads to the host budget and avoid waiting on malformed framing. Enterprise has a ten-second socket timeout.

## Local evidence

Used `/tmp/maple-durable-1223/env/bin/python` with `PYTHONPATH=$PWD`. Pytest warned about the default asyncio fixture loop scope.

```text
$ python -m pytest -q -o addopts= tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py
111 passed in 2.91s
$ python -m pip check
No broken requirements found.
```

Pattern scan of tracked and nonignored untracked files and the five outgoing patches checked private key headers, common token formats, credential assignments and authenticated URLs. The three matches were existing test fixtures with example credentials.

```text
working tree candidates 3 [b'tests/autonomy/test_mcp_live_discovery.py', b'tests/autonomy/test_server.py', b'tests/test_doctrine_state.py']
outgoing patch candidates 0
```

No dependency change. Ran pip-audit in process with DNS and connections blocked, reading cached advisory responses without freshness checks. Strict mode stopped on the editable first-party package, reviewed here. The following result covers installed third-party packages only and excludes advisories newer than the local cache.

```text
ERROR:pip_audit._cli:maple-oss: distribution marked as editable
$ pip-audit --local --skip-editable --progress-spinner off
No known vulnerabilities found
Name      Skip Reason
--------- -------------------------------
maple-oss distribution marked as editable
```

## Recheck · 6281d75..1963102

**G5 security sign-off.** The earlier blocking finding is closed. Empty local resume and cancel requests now validate header syntax, media cardinality and unsupported encodings before dispatch. Loopback tests verify both missing and zero Content-Length, denied duplicates and valid empty requests. Parser tests cover malformed and folded headers.

The rejection drain now uses a single monotonic half-second deadline, bounded chunks and timeout restoration. The separate oversize drain can consume up to the greater of the configured limit and 64 KiB to preserve error delivery. Those bytes never enter JSON decoding or admission. Valid declared payloads still use the host limit. This change does not add a general timeout for local accepted requests. Short-read network coverage uses plain HTTP. No TLS half-close result is claimed.

The repeated credential-pattern scan of all outgoing patches returned `0` matches. No dependency changes since the offline audit above. Same interpreter and asyncio fixture warning.

```text
$ python -m pytest -q -o addopts= tests/test_http_contract.py tests/test_request_contracts.py tests/autonomy/test_request_fields.py tests/autonomy/test_enterprise_server.py
134 passed in 11.78s
```
