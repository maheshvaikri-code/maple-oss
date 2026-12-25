# MAPLE Connect Phase 2 · 25 December 2026

[Brief](../briefs/connect-phase2.md) · [Plan](../plans/connect-phase2.md) · [Review](../reviews/connect-phase2.md) · [Provider guide](../connect-phase2.md)

## History

Starting at eb5c87d with WhatsApp and Telegram, b456147 established the shared HTTP contract. 2ac3958 implemented notifications, 180978f email and ed5c880 workplace chat. a18762c added SDK exports, the offline inventory, documentation and HTTP serialization tests for all 17 providers. The three read-only snapshot operations remain separate.

## Verification

On macOS with Python 3.12, Black and isort checked maple and tests/connect. Flake8 checked maple. Mypy checked maple and tests/connect. The broader pytest invocation covered tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. Local and installed Connect runs also used an audit hook rejecting non-loopback socket connects and DNS requests.

```text
174 files would be left unchanged.
Success: no issues found in 174 source files
1086 passed in 52.44s
222 passed in 0.60s
Successfully built maple_oss-2.3.0.dev0+connect.a18762c-py3-none-any.whl
All guide examples passed
........................................................................ [ 32%]
........................................................................ [ 64%]
........................................................................ [ 97%]
......                                                                   [100%]
222 passed in 0.54s
390c4a0f5fa2ef353a20efb4f31befc62a9055b4291a931f3a94db0aa91a6d03  maple_oss-2.3.0.dev0+connect.a18762c-py3-none-any.whl
```

Counts overlap. The wheel was built offline from the tracked archive with a development version applied only to the staging copy. Installed to a fresh target using existing dependencies. The pytest-asyncio fixture scope deprecation warning remains.

## Evidence boundaries

All 17 operations ran through the Core registry with synthetic credentials and an in-memory substitute for the HTTPS socket. The actual HTTP serializer produced the request bytes. Assertions cover the fixed host, message size, form or JSON encoding, one request on success, wrong-tenant denial, explicit refusal and destination rejection. Provider tests check envelopes and receipt parsing. Further tests reject malformed bodies, HTTP redirects and rate-limit responses. The CLI inventory and SDK guide run without a connected account.

No TLS handshake with a provider, account validation, real delivery, webhooks or production deployment occurred. The inventory count describes implemented provider operations. It does not count live accounts, rows, destinations or dynamically discovered MCP tools.
