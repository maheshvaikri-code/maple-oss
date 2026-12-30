# G4 review of the README handbook

**Code Reviewer · 2026-12-29 · Pass**

Reviewed the working-tree [README](../../README.md) against `a22be06d` and the request for a beginner-to-advanced guide, diagrams, capability inventory, component exercises and deployment instructions. No blockers or major findings.

## Findings

**Minor · Observe, “Read the evidence for one ticket”**. The initial draft directed readers from an aggregate HTML report to a single trace without a command to retrieve it. The fixture contains status and duration fields but no expected answer. Use the CLI’s `trace demo-12` command and compare the failed lookup with the successful workflow status. See [demo events and trace filter](../../maple/observe/__main__.py) and the [HTML renderer](../../maple/observe/dashboard.py).

## Scope and evidence

The ticket narrative connects the offline exercises to the distributed recovery drill. The component tables identify where to start and distinguish integration contracts from authorized operations. I checked the NATS launch instructions against [the example](../../examples/distributed_agents.py), the pool limits against [the pool guide](../agent-pools.md), the mailbox address example against [the profile](../mailbox.md), and local Markdown targets and heading fragments against the checkout. The deployment chapter identifies which trials use disposable infrastructure and which operational decisions remain open.

I ran `.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_quickstart_languages.py tests/test_release_workflows.py -k 'readme or quickstart'`. Pytest warned about the unset default asyncio fixture loop scope.

```text
======================= 4 passed, 13 deselected in 9.82s =======================
```

I extracted each fenced Python example and ran it in its own Python 3.12 process with assertions enabled. All five exited successfully. Selected output follows.

```text
worker Hello, MAPLE!
https://example.test/handbook/17
interrupted []
completed ['Select Reset password.']
```

Printing kind, status, tool and duration in milliseconds for the demo generator’s `demo-12` events gave

```text
model ok  360
tool error lookup 36
workflow ok  36
eval ok  36
```

`git diff --check a22be06d -- README.md` returned no diagnostics. This review did not render Mermaid diagrams, contact external services, launch deployments or run the complete test suite.
