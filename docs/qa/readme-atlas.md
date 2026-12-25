# MAPLE guide verification · 25 December 2026

[Scope](../briefs/readme-atlas.md) · [Plan](../plans/readme-atlas.md) · [Review](../reviews/readme-atlas.md)

From bfb9d1c on feat/maple-web, 7c52fff set coverage, c58ba43 updated Bot and Web, 0e65081 covered launch, n8n and the historical site, 2a980bb covered examples and demos, and b1333ff integrated Core, changelog and the supplementary n8n README. Four .Doctrine manuals were excluded. Graphify was unavailable. Writers checked the implementation, tests and qualification reports directly.

## Reader checks

The old introductory send produced an undeliverable warning. A separate link recipe exceeded the ten-second probe deadline with no peer. The new quickstart uses a real echo handler and checks the reply. The link recipe tests refusal with missing security configuration. A temporary Python 3.12 virtual environment installed the local Core sources in editable mode, ran the offline doctor and executed the quickstart. In the development environment all twelve root Python blocks exited zero in separate processes with transient test credentials, without a model call. The team example forms a team only. Harness exercised synthetic cases.

```text
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
worker Hello, MAPLE!
{'phase': 'active'}
worker-agent
README has all 5 required sections
```

Focused Python command and output for b1333ff

```text
python -m pytest -q -o addopts= tests/test_release_workflows.py tests/test_ci_workflows.py tests/mailbox tests/observe tests/test_bot_cli.py tests/test_bot_engine.py tests/adapters/test_crewai_adapter.py
368 passed in 4.46s
```

The existing pytest-asyncio fixture scope warning remains. The Web writer used an isolated offline install, included root LICENSE and NOTICE after an initial incomplete copy, and tested Chrome on a temporary port. The initial renderer invocation lacked the default headless shell. The final check used Playwright with the installed Chrome channel and a temporary Mermaid 11.12.2 distribution outside the project. Each Mermaid block was rendered to SVG with network requests blocked and checked for XML errors. A separate check resolved relative Markdown links and heading fragments in the ten guides and changelog. External URLs and hosting-specific styling are outside this check.

```text
ℹ tests 65
ℹ pass 65
ℹ fail 0
Northstar Supply
Apex Industrial
No match
299 relative links 0 errors
28 diagrams
```

The launch checks ran locally. Bot returned source line references. The examples writer exercised a local NATS round trip and the demo package using a local test client. Selected outputs

```text
🎉 ALL QUICK FIXES WORKING!
🎉 ALL IMPORTS SUCCESSFUL! Killer demo should work!
[demo.md:1-1]
[pickup.md:1-5]
echo-worker replied: Hello, MAPLE!
status 200 2.2.0
performance 200 live_measurement
Completed: 0/3 demos
```

The legacy quick demo failure is documented in the [demo package guide](../../demo_package/README.md). Three n8n workflow files parsed. The missing client blocks end-to-end execution. The historical website source is outside the checkout. This documentation change did not run a full release suite, invoke paid services, repeat remote trials, publish or deploy.
