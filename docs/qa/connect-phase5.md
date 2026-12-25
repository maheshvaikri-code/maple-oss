# Business metadata qualification · 25 December 2026

[Brief](../briefs/connect-phase5.md) · [Contracts](../plans/connect-phase5.md) · [Design](../adr/207-connect-business.md) · [Review](../reviews/connect-phase5.md) · [Guide](../connect-phase5.md)

## Work history

Based on 26f1d01 on feat/maple-connect. Commits 9e6c75b and 8af55e3 scoped the work and mapped the data. Three independent packages added ERP (09a97a6), CRM (6397bc5) and finance (db50214). Commit 33665bc added the catalog, SDK, CLI, gateway tests and guide. Flake8 flagged an 89-character reference. Commit 3c49ac7 wrapped the reference and numbered the guide’s finance placeholders. The released source version is unchanged. The private wheel uses a staged development version.

## Coverage and limitations

The initial 525-test baseline grew by 110 provider checks and 101 gateway checks. Test counts overlap. All 50 readers went through the Core registry with an in-memory HTTP connection. Cases cover exact route, credentials, approval, tenant isolation, refused calls, immutable configuration, extra arguments, redirects, provider errors, wrong record identifiers, malformed fields and audit redaction. The guide refused all 50 operations offline.

A disposable HTTPS server bound to 127.0.0.1 served synthetic fixtures for every configurable authority. The first call used an untrusted certificate and failed before HTTP. The test process then trusted only the temporary test certificate for the local endpoint via SSL_CERT_FILE. The harness checked the received path, Host header, selected result and absence of canaries in audit. The other 37 readers used the memory transport only. Python audit hooks blocked external connections and DNS in the Connect verification runs. No provider requests, live payments or customer data.

Selected output from source, wheel build, fresh target installation tests and installed HTTPS trial on macOS with Python 3.12

```text
736 passed in 1.18s
Successfully built maple_oss-2.3.0.dev0+connect.3c49ac7-py3-none-any.whl
All guide examples passed
736 passed in 1.22s
Untrusted certificate rejected
13 loopback HTTPS readers passed ['akeneo', 'commercetools', 'dynamics365', 'erpnext', 'freshdesk', 'gorgias', 'magento', 'pipedrive', 'salesforce', 'shopify', 'snipeit', 'woocommerce', 'zendesk']
804eab12a8c348e9ab793c3c0f8671d702ca385b98f27a4b062da562805d0bba  maple_oss-2.3.0.dev0+connect.3c49ac7-py3-none-any.whl
```

Black, isort and mypy checked maple and tests/connect. Flake8 checked maple. The broader regression run covered tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. The existing pytest-asyncio fixture loop scope warning persists. Full repository and hosted CI matrices were outside this preview.

```text
Success: no issues found in 200 source files
No broken requirements found.
1600 passed in 53.01s
```

## Dependency check

Resolved the active Python 3.12 base requirements and their transitive dependencies from installed metadata. Ran pip-audit with --disable-pip --no-deps against those 13 exact pins. A temporary offline adapter served the original PyPI JSON bodies from the local pip-audit cache keyed by normalized project and exact version. Network operations were blocked. Each row shows package, version, cached response date and count of vulnerability entries. This covers the base runtime at the snapshot date. It excludes optional extras and does not replace a fresh online release audit.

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
