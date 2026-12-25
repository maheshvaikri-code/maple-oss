# Management qualification · 25 December 2026

[Brief](../briefs/connect-phase7.md) · [Plan](../plans/connect-phase7.md) · [Decision](../adr/209-connect-management.md) · [Guide](../connect-phase7.md) · [Reviews](../reviews/connect-phase7.md)

## Work history

Starting at 0f8bc8e, b1dd754 defined the shared contracts. Commit 8b9960f added concurrency, rate and circuit controls. Commit 516ebd0 implemented compatibility and Observe reporting. Commit b1fa39a added the credential resolver and rotation. Commit ae688bc integrated the manager, registry, CLI and a test that constructs all 195 actual factory bindings. Review led to clock hardening in 40b979a. Commit 0f74922 added runnable examples and the standalone trial.

A first baseline attempt saw test files before their modules existed. The isolated 0f8bc8e archive established a clean baseline. During parallel development, the reporting tests initially expected only chat-category matches and used an incorrect PyPI tuple. The corrected fixtures exercise substring matching including Chatwoot and the actual package reader. An early local CSV fixture used label instead of the required name column. Two new health tests first exposed the missing condition field. Six clock tests reproduced nonfinite, throwing, invalid and backward readings. No checks were skipped or disabled.

## Acceptance checks

- All 195 packaged operations were installed. The 192 requiring approval were refused without reaching credential, database or HTTP dispatch. Local lookups checked allowed and refused IDs. Revocation during approval or renewal blocked dispatch. Previously issued registries stayed invalid after disable and re-enable, grant replacement or removal and reinstallation.
- Rotation and refresh exercised concurrent followers, revocation, expiry, failed callbacks, malformed results, sensitive error text and replacement pairs. OAuth exchange used host callbacks with synthetic tokens. No provider requests.
- Deterministic clocks exercised sliding windows, exclusive probes, late completions, invalid tickets, overload, cooldown recovery and cancellation. The manager kept guard counters through policy changes.
- A real private SQLite journal and local Observe ledger recorded correlated outcomes. Simulated failures checked pre-dispatch audit refusal, ambiguous terminal audit and optional telemetry failure. The POSIX concurrency trial checked 200 calls, 16 workers, one renewal and exact audit-to-trace counts. It is a correctness check, not a production benchmark.

## Recorded output

macOS with Python 3.12. Baseline, clock regression before and after, final source, staged development wheel, isolated install, and installed trial respectively. The Connect verification harness blocked outbound connections and DNS except loopback. Counts overlap.

```text
942 passed in 1.48s
6 failed, 14 passed in 0.07s
20 passed in 0.04s
1013 passed in 1.66s
Successfully built maple_oss-2.3.0.dev0+connect.0f74922-py3-none-any.whl
All guide examples passed
1013 passed in 1.70s
06416c360f3b64b5620ebcbc2d2177ac7694461a1ad7fbd6c1e4abec5e50c710  maple_oss-2.3.0.dev0+connect.0f74922-py3-none-any.whl
{'denied': 50, 'rate_limited': 50, 'success': 100}
16 threads, 200 calls, 1 renewal, 100 successes, 400 audit rows, 200 correlated Observe events
```

## Dependency checks

No dependency additions. pip-audit used the cached, unmodified PyPI JSON response matching each installed base runtime package and version. An offline adapter blocked network and used --disable-pip --no-deps on the 13 resolved pins. The last column is the count of vulnerability entries as of the listed response date. Optional extras and later advisories are outside this snapshot.

```text
asyncio-mqtt 0.16.2 Fri, 25 Dec 2026 02:33:02 GMT 0
cryptography 51.0.1 Fri, 25 Dec 2026 02:33:02 GMT 0
websockets 17.4 Fri, 25 Dec 2026 02:33:03 GMT 0
pydantic 2.14.4 Fri, 25 Dec 2026 02:33:03 GMT 0
python-dateutil 4.0.0 Fri, 25 Dec 2026 02:33:03 GMT 0
paho-mqtt 2.2.0 Fri, 25 Dec 2026 02:33:03 GMT 0
cffi 2.1.1 Fri, 25 Dec 2026 02:33:02 GMT 0
annotated-types 0.8.0 Fri, 25 Dec 2026 02:33:02 GMT 0
pydantic-core 2.50.5 Fri, 25 Dec 2026 02:33:03 GMT 0
typing-extensions 4.16.0 Fri, 25 Dec 2026 02:33:03 GMT 0
typing-inspection 0.4.5 Fri, 25 Dec 2026 02:33:03 GMT 0
tzdata 2026.6 Fri, 25 Dec 2026 02:33:03 GMT 0
pycparser 3.12 Fri, 25 Dec 2026 02:33:03 GMT 0
WARNING:pip_audit._cli:--no-deps is supported, but users are encouraged to fully hash their pinned dependencies
WARNING:pip_audit._cli:Consider using a tool like `pip-compile`: https://pip-tools.readthedocs.io/en/latest/#using-hashes
No known vulnerabilities found
```

## Regressions

Black, isort and mypy with --ignore-missing-imports checked maple and tests/connect. Flake8 checked maple. pip check verified installed dependency consistency. The first run selected tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. The second selected tests/observe. The existing pytest-asyncio fixture loop scope warning remains. The full repository and hosted CI matrices were outside this private qualification.

```text
Success: no issues found in 222 source files
No broken requirements found.
1877 passed in 53.46s
104 passed in 5.78s
```
