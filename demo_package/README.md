# MAPLE external demo package

Use the local dashboard to check which MAPLE version imports and time a
small batch of Python operations. This historical presentation kit is
separate from the [MAPLE Web browser pilot](../apps/maple-web/README.md)
and [Observe](../docs/observe.md).

## Requirements

Use a virtual environment with the [Core checkout](../README.md) installed.
The dashboard uses Python's standard HTTP server. Keep it on localhost,
with port 8888 available. It provides no authentication or TLS.

## Run a demo

From the repository root, run the following commands.

```bash
python -m pip install -e .
cd demo_package
python web_dashboard.py
```

### Workflow

1. Open <http://localhost:8888/> while the server runs.
2. Check `/api/status` for `maple_available` and the imported version.
   The feature flags are constants.
3. Visit `/api/performance` and check for `live_measurement` or
   `measurement_failed`. Each successful request times 100 message
   constructions and 100 result mappings. It sends no messages.
4. Treat the rates and comparisons in `/api/demo` as fixed presentation text.
   Stop the server with Ctrl+C.

## Architecture

```mermaid
flowchart LR
    B[Local browser] --> H[HTTPServer on localhost]
    H --> P[Embedded HTML]
    H --> S[Status handler]
    H --> D[Fixed demo responses]
    H --> M[Performance handler]
    S --> C[Local MAPLE import]
    M --> C
```

## Sequence

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as Dashboard
    participant C as Python Core
    B->>H: GET /api/performance
    H->>C: Construct messages and map results
    alt Both loops finish
        C-->>H: Local objects
        H-->>B: Rates and live_measurement
    else Exception
        H-->>B: Error and measurement_failed
    end
```

## Contents

- [Launcher](launch_demos.py) and [guided experience](complete_experience.py)
  offer menus for older scripts. Inspect individual results before using
  any summary.
- [Quick demo](quick_demo.py) slices a `MessageID` and imports `LinkManager`
  from the package root. Both operations fail in this checkout. The script
  can finish with zero successful sections and still exit normally.
- [Comprehensive demo](maple_demo.py) and [focused examples](examples/)
  preserve earlier resource, link and performance walkthroughs.
- [Setup](setup_demo.py), [validation](validate_package.py),
  [installation notes](INSTALLATION.md) and the [package summary](PACKAGE_SUMMARY.md)
  describe the original kit. Use the [Core API reference](../docs/api-reference.md)
  for current interfaces.

## Release boundary

The [Core manifest](../MANIFEST.in) includes the top-level Python examples
and leaves this kit out of the source distribution. The dashboard provides
no evidence of end-to-end throughput, compliance or deployment readiness.

## Changelog

[Core 2.0.0](../CHANGELOG.md#200---2026-08-29) documented the packaging
boundary. Check [VERSION](../VERSION) for the checkout's Core version and
[Unreleased](../CHANGELOG.md#unreleased) for subsequent browser and
observability previews.
