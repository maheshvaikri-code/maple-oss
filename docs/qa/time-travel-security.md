# Time Travel security review · ADR 265

**Verdict — approved for local synthetic preview only.** No blocking findings in c10b2f7c..cb329764 or the subsequent attribution, interpreter restart test and replay comparison changes through e74333a1. No approval for external release or use with real data.

## Trust boundary and findings

The assets are the launch key, tenant history, recorded decisions and branch identity. Entry points are the private launcher, trusted Python owner and four browser operations. The main risks are reading another tenant, transferring authority to a new decision, or producing an external effect during replay.

- Studio binds to IPv4 loopback. Each listener has a fresh bearer key and a fixed tenant. The shared handler requires exact Host and Origin, checks authorization before reading the body and again before dispatch, caps requests at 1 MiB and JSON depth at 12, and limits concurrent requests to 12. Responses use no-store and same-origin restrictions. Only three fixed assets are served. Dynamic text uses DOM text nodes.
- Studio accepts exact request fields. The journal validates canonical identifiers, checkpoint indices and primitive edits. Parameterized queries bind tenant and record identity. The lab accepts only an owner connection via a private Unix socket. Database statement and lock timeouts are 8 and 3 seconds. PostgreSQL has TCP disabled in the launcher.
- Capture verifies a completed fixture and its separate reviewer. Replay reads stored values. Fixed local handlers run only for the simulated suffix. A branch requires fresh review and has no approval or delivery operation. Child creation serializes per tenant, binds the retry key and checks the revision before writing. Each tenant can store 33 records with at most 16 KiB of JSON evidence each.
- The worker and restart helpers use constant Python source and separate subprocess arguments with deadlines. The deliberate worker exit and simulated database damage are confined to disposable tests. No user-controlled command, SQL fragment, HTML string, destination or provider enters execution.
- **Operating limit.** The launcher prints a reusable key to a private terminal. Signing out clears the tab. Stop the listener to invalidate the key. Do not forward ports or capture launcher stdout in logs. The local OS account, database owner and Python callers are trusted. Digests detect accidental damage under that assumption.

## Evidence

Ran the following in the local unprivileged PostgreSQL and Chrome environment. Pytest also emitted a pytest-asyncio default fixture loop scope deprecation warning.

~~~text
$ python -m pytest -q -o addopts= -p no:cacheprovider tests/test_time_travel.py tests/test_travel_store.py tests/test_travel_scenario.py
...........................................                              [100%]
43 passed in 9.99s
$ node apps/maple-web/tests/time-travel.mjs
Time Travel · login, replay, stale recovery, exact retry, nested comparison, layouts and logout passed
$ python -m tools.design_references
26 design references verified
$ python -m pip check
No broken requirements found.
~~~

Coverage included invalid keys and origins, competing listeners, tenant mismatch, malformed edits, approval and tool injection rejection, stale digests, conflicting retries, tampered records and preservation of the original. The browser test checked credential handling, storage, destinations and rejection of a changed replay value. Inspected the existing sign-in, desktop, mobile and zoom captures for visible keys and review labels.

A local pattern scan of outgoing patches and changed working files through e7499f09 checked common token prefixes, private key markers, URL credentials and literal secret assignments. Its only match was the public synthetic submission identifier in maple/timetravel/__init__.py. Reviewed the subsequent browser patch manually. No credential found.

No manifests or lockfiles changed. In apps/maple-web, npm audit --offline --json returned this excerpt.

~~~json
{
  "auditReportVersion": 2,
  "vulnerabilities": {}
}
~~~

Offline results cannot establish current advisory coverage. pip-audit was unavailable and pip check verifies compatibility only. No external advisory calls were authorized. A current dependency vulnerability assessment remains outstanding for any release.
