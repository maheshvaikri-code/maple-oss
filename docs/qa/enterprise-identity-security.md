# Enterprise identity · G5 security

**Signed off for the local, single-tenant scope** of `681f0ee..b62cd11`. No blocking findings. This review covers the brief and ADR 220. Production ingress and external directory operations remain outside this verdict.

The assets are tenant data, pending decisions and reviewer attribution. Requests enter through the TLS listener and cross host permission, assignment and audit callbacks. Principal risks are replay under a different client, stale authority and self-review.

- The listener requires a trusted TLS client and uses the peer leaf for token confirmation. Pinned issuer keys, fixed algorithm and type, claim validation and explicit active status precede host authorization. Provider errors deny admission without including credentials in the response.
- POST requests use bounded reads and reject duplicate JSON fields, multiple lengths and transfer encoding. The server verifies credentials again after reading the body, checks the exact permission and independent assignment, and requires explicit audit acknowledgement. Decisions cannot replace arguments. Human response actors come from the verified subject.
- Some route families have broad scope mappings. Unknown paths can reach admission callbacks before dispatch returns an error. Treat admission records as attempted access only. Enforce the documented exact path allowlist, immutable ownership and callback timeouts. The ten-second socket timeout is an inactivity limit. The listener has no global worker cap.
- No new SQL, shell interpolation, dynamic execution, remote key retrieval or request-selected filesystem paths. The CI report uses a temporary file. The working tree pattern scan for private keys, token prefixes, JWTs and credential URLs matched only five existing test files containing synthetic examples and assertions. The same scan of added lines across all four Git patches returned `0`.

## Local evidence

With `PYTHONPATH=$PWD` and `/tmp/maple-durable-1223/env/bin/python`, ran `-m pytest -o addopts= -q tests/security/test_access_{token,policy}.py tests/autonomy/test_enterprise_server.py` and `-m pip check`. Selected output follows.

```text
98 passed in 3.99s
No broken requirements found.
```

No dependency declarations changed. The local-only `pip-audit --local` run could not refresh advisories with network access disabled. Its error included `Failed to establish a new connection: offline`. I checked cached PyPI vulnerability lists in the pip-audit cache by installed name and version for the security extra and related packages. Keep a fresh advisory audit in release checks.

```text
cryptography 51.0.1 []
pyjwt 2.15.1 []
cffi 2.1.1 []
pycparser 3.12 []
bcrypt 5.1.0 []
```

## Follow-up through 830458b

**Local sign-off stands.** POST now requires a single decimal length and one JSON media type, with optional UTF-8 charset. Transfer encoding, duplicate lengths and GET payloads are refused before recorded admission. Four malformed framing cases returned 400 with approval pending and no admission logged. The resume and cancel regressions verify that inherited handlers skip a second drain after parsing. JSON responses close the connection, so the parsed body belongs to a single request. No new dependencies. The same Git patch scan returned `0` matches for `b62cd11..830458b`. Repeating the three suites above produced

```text
104 passed in 7.38s
```
