# Enterprise operations qualification · 2026-12-25

Baseline 4f0f2d6, tested revision dd0dbbe. Private synthetic macOS host with Python 3.12, PostgreSQL 17, NATS, OpenSSL and Chrome. No external identity provider, customer data, remote regions, live connector service, production database or sustained load.

## Regional policy and failover

Two managers shared the PostgreSQL store. Four concurrent callers dispatched eight east calls. A failed east probe moved the next eight to west. Reconfigured to west only. Captured the WAL flush position and all control and journal records. The coordinator refused an unfenced promotion. Stopped the disposable primary, verified PID file and socket absent, moved its original data directory and withheld permissions. With no writer, dispatch failed closed. Rechecked candidate identity, recovery state, replay coverage and exact table contents. A host callback promoted the private standby. After postchecks, the connection factory switched and west served the next request. The final 34 journal events retained all 17 successes. Both clusters stopped. This is controlled single-host evidence. Independent physical fencing and remote routing are host responsibilities.

Repeated after the audit fix. Selected terminal output follows.

```text
{'maple_connect_controls': 2, 'maple_connect_journal': 32}
unfenced promotion refused denied
waiting for server to shut down.... done
server stopped
no writer control_unavailable
waiting for server to promote.... done
server promoted
WAL 0/1567C88 coordinator promoted post-promotion {'calls': 17, 'successes': 17, 'failed': 0, 'denied': 0, 'incomplete': 0, 'cost_micros': 187, 'rows': [{'calls': 8, 'successes': 8, 'failed': 0, 'denied': 0, 'incomplete': 0, 'cost_micros': 88, 'region': 'east', 'operation': 'probe.read'}, {'calls': 9, 'successes': 9, 'failed': 0, 'denied': 0, 'incomplete': 0, 'cost_micros': 99, 'region': 'west', 'operation': 'probe.read'}]}
```

## Identity, console and usage

Two independently signed synthetic issuers reused a subject and key ID. Mappings stayed separate. Tests refused incorrect signatures, tenant and audience, expired or excessive lifetimes, untrusted headers, forged roles, wrong origin, stale or foreign CSRF and duplicate JSON fields. A missing terminal acknowledgment preserved an incomplete event and the stale edit was refused.

Chrome used new private profiles and a per-trial certificate pin. The first harness configuration blocked loopback resolution. Excluding only 127.0.0.1 restored access. The fixture marks the WSGI environment as HTTPS and applies a four-second socket timeout. The installed build rendered at 1400×900 and 390×900 without horizontal page overflow. Checked search, filters, reset focus, Escape to cancel, pause and resume, role visibility, end of audit history and same-origin requests. The operator issued exactly two writes. No screen reader or physical mobile device was used.

```text
validated operator [
  'GET /',
  'GET /snapshot',
  'POST /change',
  'GET /snapshot',
  'POST /change',
  'GET /snapshot'
]
42 events, last page verified
validated auditor [
  'GET /',
  'GET /snapshot',
  'GET /events?after=0',
  'GET /events?after=42'
]
validated viewer [ 'GET /', 'GET /snapshot' ]
```

## Catalog and journal

test_catalog.py covers release ordering, collisions, malformed versions, compatibility, explicit custom consent, metadata isolation, attach mismatch and a successful pinned call. test_journal.py covers duplicate and competing settlements, tenant isolation, pricing at start, pagination and unavailable storage. Price estimates exclude unpriced operations. The table is append-only through the API. Host database privileges still matter. Large histories require capacity planning.

## Engineering checks

Black, Flake8, mypy, pip check, offline dependency review, source Connect, wider integration selection, staged release checks, wheel, installed Connect and combined repository output follow. isort and git diff --check were silent. Test counts overlap. pip-audit consumed cached December 25 advisory responses for the installed runtime including PyJWT and pg8000 with network disabled. This is a snapshot. Repeat with fresh advisories before external release. Pytest warned about the unset asyncio fixture loop scope.

```text
246 files would be left unchanged.
0
Success: no issues found in 246 source files
No broken requirements found.
coverage 17 17 missing set()
No known vulnerabilities found
1217 passed in 2.00s
2081 passed in 53.83s
16 passed in 0.01s
Successfully built maple_oss-2.3.0.dev0+connect.dd0dbbe-py3-none-any.whl
All guide examples passed
1217 passed in 2.05s
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
4671 passed, 7 skipped, 5 subtests passed in 338.57s (0:05:38)
```

The combined run used the staged source with the private version stamped consistently across all five version locations, a fresh Unix-socket PostgreSQL instance, recovery drill and private loopback NATS server. Both services shut down.
