# Independent G5 QA · enterprise identity

**FAIL at b62cd11** (base 681f0ee). Return to G3 for criterion 1. QA only. Security review is separate.

## Reproduction

Use the synthetic Lab in `tests/autonomy/test_enterprise_server.py` on loopback. Send POST to DECIDE via `lab.connection()` with a valid reviewer bearer, two separate Content-Type headers in order (`application/json`, `text/plain`), one correct Content-Length and `{"approved":true}`. Expect 400, no audit and pending approval. Observed status and resulting store state were

```text
conflicting content types 200 approved
```

An authenticated reviewer could mutate a record with ambiguous request metadata. Require one content type on POST and cover this case with a regression.

## Additional checks

Used ephemeral keys and the real TLS fixture. The following output covers criteria 1–4. Concurrent requests used a valid subject, empty subject, Unicode subject and valid subject. Rotation replaced key material under the same key ID. The last two calls used the human response route with audit disabled and then enabled. All these checks matched expectations.

```text
lifetimes [(899, 200), (900, 200), (901, 401)]
unknown 403
concurrent [200, 401, 401, 200]
rotation old,new 401 200
approved None 400 pending
approved 1 400 pending
approved 'false' 400 pending
approved [] 400 pending
no audit 403 []
audited 200 ['reviewer']
subject length [(127, 200), (128, 200), (129, 401)]
token bytes [(4093, 200), (4094, 200), (4095, 200), (4097, 401), (4098, 401), (4099, 401)] 4089
token bytes 4096 200
token bytes 4096 200
```

The 4089 value was the first padded candidate length. Alternate key ID lengths yielded exactly 4096 bytes. Provisioning, operational limits and rollback appear in `docs/enterprise-identity.md`.

## Regression

```sh
PYTHONPATH=$PWD /tmp/maple-durable-1223/env/bin/python -m pytest -q tests/autonomy tests/security tests/core tests/test_engineering_evidence.py
```

Selected output from the run started on the clean candidate before concurrent G3 edits.

```text
platform darwin -- Python 3.12.16, pytest-9.2.0, pluggy-1.7.0
tests/autonomy/test_enterprise_server.py ........                        [ 11%]
tests/security/test_access_policy.py ................................... [ 70%]
tests/security/test_access_token.py .................................... [ 73%]
================== 1301 passed, 3 skipped in 70.24s (0:01:10) ==================
```

## Re-verification at 830458b

The original reproduction now returns 400 with no admission or state change. The new `test_invalid_framing_leaves_request_pending` covers the reported case. I independently exercised these variants with the same loopback certificates and authorized reviewer. POST output shows HTTP status, approval state and admission count.

```text
conflicting types 400 pending 0
reversed types 400 pending 0
identical types 400 pending 0
missing type 400 pending 0
combined types 400 pending 0
wrong charset 400 pending 0
duplicate length 400 pending 0
missing length 400 pending 0
signed length 400 pending 0
separator length 400 pending 0
transfer encoding 400 pending 0
valid UTF-8 200 approved 1
```

With a fresh fixture, GET output shows declared body length, HTTP status and admission count. Agent resume and cancel returned the expected service-unavailable status for an unconfigured registry with no mock and no client timeout.

```text
GET length 1 400 0
GET length 0 200 1
resume 503
cancel 503
```

Regression run with skip reasons

```sh
PYTHONPATH=$PWD /tmp/maple-durable-1223/env/bin/python -m pytest -q --no-cov -rs tests/autonomy tests/security tests/core tests/test_engineering_evidence.py
```

```text
tests/autonomy/test_enterprise_server.py ..............                  [ 11%]
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
================== 1307 passed, 3 skipped in 68.22s (0:01:08) ==================
```

**Final QA verdict — PASS at 830458b** for the local identity brief. The framing finding is resolved. Three unrelated optional protobuf checks remain unverified. Security sign-off is separate.
