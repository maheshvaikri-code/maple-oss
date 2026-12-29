# MAPLE external demo package

Use this historical presentation kit to check the local MAPLE import and time two Python operations. For a browser agent workspace see [MAPLE Web](../apps/maple-web/README.md). For recorded runs and traces see [Observe](../docs/observe.md).

## Requirements

Use Python 3.12 in a virtual environment with the [Core checkout](../README.md#installation) installed. Run commands from the repository root. The first check uses only local objects. It requires no port, API key, broker or browser.

## Run a demo

Call the [dashboard](web_dashboard.py) handlers directly. A small stand-in prints the data they would normally send as JSON.

```sh
python - <<'PY'
from types import SimpleNamespace
from demo_package.web_dashboard import MAPLEDashboardHandler

sink = SimpleNamespace(send_json_response=print)
MAPLEDashboardHandler.serve_api_status(sink)
MAPLEDashboardHandler.serve_api_performance(sink)
PY
```

Expect two dictionaries. Look for `'maple_available': True` and the imported version in the first, then `'status': 'live_measurement'` in the second. Rates vary by machine and run. If the import fails, check the active environment. The dashboard puts the checkout first on the Python search path.

### Workflow

For the optional browser view, use an isolated local environment with port 8888 free. The server has no authentication or TLS and allows cross-origin reads of its JSON. Keep it on localhost and use synthetic data only.

1. Run `python demo_package/web_dashboard.py` and wait for the startup message.
2. Open <http://localhost:8888/>. The page refreshes status every ten seconds and timing data every five seconds.
3. Inspect the JSON paths below. Check the response body even on HTTP 200.
4. Stop the server with Ctrl+C.

| Path | What changes | What it tells you |
| --- | --- | --- |
| `/api/status` | Import result, version and timestamp | The process can load Core. The feature flags are constants. |
| `/api/performance` | Two timed loops on each request | Rates for constructing 100 messages and mapping 100 successful results. On `measurement_failed`, inspect `error`. |
| `/api/demo` | Nothing | The rates, comparisons and feature claims are fixed presentation text. |

## Architecture

```mermaid
flowchart LR
    B[Local browser] --> H[Local HTTPServer]
    H --> P[Embedded HTML]
    H --> D[Fixed demo responses]
    H --> S[Status handler]
    H --> M[Performance handler]
    S --> C[Local MAPLE import]
    M --> C
```

## Sequence

Each timing request runs fresh work. Neither loop sends a message or waits for another agent.

```mermaid
sequenceDiagram
    participant B as Browser
    participant H as Dashboard
    participant C as Python Core
    B->>H: GET /api/performance
    H->>C: Construct messages and map results
    alt Both loops finish
        C-->>H: Local objects
        H-->>B: HTTP 200 with rates and live_measurement
    else Exception
        H-->>B: HTTP 200 with error and measurement_failed
    end
```

## Contents

- [Launcher](launch_demos.py) and [guided experience](complete_experience.py) offer menus for older scripts. Inspect individual results before using a summary.
- [Quick demo](quick_demo.py) slices a `MessageID` and imports `LinkManager` from the package root. Both operations fail in this checkout. A normal exit can hide failed sections.
- [Comprehensive demo](maple_demo.py) and [focused examples](examples/) preserve earlier resource, link and performance walkthroughs.
- [Setup](setup_demo.py), [validation](validate_package.py), [installation notes](INSTALLATION.md) and the [package summary](PACKAGE_SUMMARY.md) describe the original kit. Follow the [Core API reference](../docs/api-reference.md) for current interfaces.

## Release boundary

The [source manifest](../MANIFEST.in) includes Python files under [examples](../examples/README.md) and leaves out this kit. Run it from a checkout. These local timings cannot establish network throughput, compliance or deployment readiness.

## Changelog

Compare the imported version with [VERSION](../VERSION). The [Unreleased notes](../CHANGELOG.md#unreleased) cover the separate browser and observability previews. The dashboard's fixed comparisons do not track those changes.
