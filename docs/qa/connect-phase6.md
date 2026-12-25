# Workplace qualification · 25 December 2026

[Brief](../briefs/connect-phase6.md) · [Plan](../plans/connect-phase6.md) · [Design](../adr/208-connect-workplace.md) · [Reviews](../reviews/connect-phase6.md) · [Guide](../connect-phase6.md)

## Work history

Phase 6 started from e11d7fe on feat/maple-connect. Commit dc05cf5 documented the contract. IT service management landed in 28ac395. Commit ae9fe53 extracted shared gateway checks and preserved the 101 existing business gateway cases. After two parallel tasks stalled, the lead completed the collaboration tests and a fresh worker finished HR. Commit dcc6782 added productivity and collaboration and 182b7af added HR. The initial 104 provider cases grew to 105 with a Deputy integer boundary test. Commit 3221aca integrated the gateway, discovery, CLI, guide, 101 gateway cases and TLS harness.

## Acceptance evidence

The verified catalog has 12 productivity, 12 collaboration, 12 HR and 14 IT service readers. Separate APIs from a single vendor count separately. The catalog test enumerates the five CLI inventories and the three local snapshot slugs. Dynamic MCP discoveries are excluded. These counts describe profiles, not configured accounts.

All readers exercised synthetic replies, including wrong IDs, invalid fields, tenant mismatch, rejected approval, altered arguments, injection into headers and paths, redirects, provider errors and redaction. Extra checks varied the sizes of otherwise valid JSON replies with trailing spaces, plus alias counts and lengths. Sixteen configurable profiles also exercised the installed wheel over loopback TLS. The remaining 34 used memory-backed HTTP. No external account calls or live data. The Check profile is sandbox-only.

Selected output from the 736-test baseline, final source and isolated wheel runs on macOS with Python 3.12. The verification harness blocked external connections and DNS in the Connect runs. The installed wheel came from a tracked archive with a staging-only development version. Results overlap.

```text
736 passed in 1.21s
942 passed in 1.51s
Successfully built maple_oss-2.3.0.dev0+connect.3221aca-py3-none-any.whl
All guide examples passed
942 passed in 1.62s
data 50
devops 25
messaging 17
business 50
workplace 50
195 distinct built-in provider and local snapshot slugs
Alias counts 0,1,255,256,257 and lengths 128,129 checked for 50 profiles
Response size checks {1048575: 50, 1048576: 50, 1048577: 50}
Untrusted certificate rejected before HTTP
16 loopback HTTPS readers passed ['canvaslms', 'confluence', 'deputy', 'frappehr', 'freescout', 'freshservice', 'freshteam', 'kimai', 'learnupon', 'openproject', 'servicenow', 'taiga', 'wordpress', 'workable', 'youtrack', 'zammad']
ab6509903714699fe258c7ef1dec4310a2cf3bed715874341af0573b2b502b23  maple_oss-2.3.0.dev0+connect.3221aca-py3-none-any.whl
```

## Dependency snapshot

The base environment contained 13 active runtime packages, including transitive dependencies. A temporary adapter served pip-audit the unmodified cached PyPI response body for each exact installed version. The audit ran offline with --disable-pip --no-deps on those pins. The last numeric column is the number of vulnerability entries at the cache date. The snapshot excludes optional extras and later advisories.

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

## Regression scope

Black, isort and mypy with --ignore-missing-imports checked maple and tests/connect. Flake8 checked maple. pip check verified the installed requirements. Regression selection included tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. The existing pytest-asyncio loop scope warning persists. The full repository matrix and hosted CI are outside this private handoff.

```text
Success: no issues found in 212 source files
No broken requirements found.
1806 passed in 52.75s
```
