# Developer metadata qualification · 25 December 2026

[Brief](../briefs/connect-phase3.md) · [Plan](../plans/connect-phase3.md) · [Review](../reviews/connect-phase3.md) · [Guide](../connect-phase3.md)

## Work history

From ef5d86d on feat/maple-connect, 2f75692 defined the metadata reader contracts. d079adc added eight source and tracking profiles, c6a5a24 added eight delivery profiles and a2f44b9 added nine infrastructure and package profiles. bee4a22 integrated the offline inventory, SDK, operator guide and HTTP tests. 0973955 documented and exercised the gateway outcome for an approved unknown alias. 8e9001c fixed integer conversion and platform count bounds.

## Verification

On macOS with Python 3.12, each provider received a synthetic response through the real Core registry and a memory-backed HTTP connection. The tests check resource mapping, exact request route, credential scheme, grant isolation, approval refusal, unknown aliases and safe field selection. Negative checks cover mismatched identity, malformed status, extra caller arguments, path injection, malformed JSON, redirects, response length and quota errors. No live provider credentials, network requests to providers or remote deployment.

The initial three provider suites passed 71 cases. Four additional integer tests failed before the correction. The updated developer suites passed 137 tests. Counts overlap with the complete Connect suite and broader regression runs. The source and installed Connect runs used a Python audit hook blocking non-loopback connections and name resolution. The wheel was built offline from the tracked archive at 8e9001c with a staging-only development version and installed into a fresh target using existing dependencies.

Selected output

```text
359 passed in 0.72s
Successfully built maple_oss-2.3.0.dev0+connect.8e9001c-py3-none-any.whl
All guide examples passed
........................................................................ [ 20%]
........................................................................ [ 40%]
........................................................................ [ 60%]
........................................................................ [ 80%]
.......................................................................  [100%]
359 passed in 0.65s
2accc45af99d9946c2007f3d6f11a84d7ab19b1b765f16fcd9bb1cf26716d496  maple_oss-2.3.0.dev0+connect.8e9001c-py3-none-any.whl
1223 passed in 52.01s
Success: no issues found in 183 source files
```

The final regression command selected tests/connect, tests/autonomy, tests/adapters, tests/llm and tests/test_cli.py. Black and isort checked maple and tests/connect. Flake8 checked maple and mypy covered the package plus Connect tests. The existing pytest-asyncio fixture loop scope warning persists. The complete repository suite, online vulnerability audit and live service qualification were outside this offline preview.
