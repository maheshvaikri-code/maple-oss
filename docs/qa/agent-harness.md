# Agent Harness qualification · 30 December 2026

**Local synthetic scope passed.** See the [phase matrix](../plans/agent-harness-qualification.md), [independent verification](agent-harness-independent.md), [code review](../reviews/agent-harness.md) and [security sign-off](agent-harness-security.md). These include the initial findings and their corrections.

## Work history

- Contracts and boundaries were committed before the parallel engine, journal and Studio work. The host composes existing AutonomousAgent turns without changing the process-wide provider registry.
- The first project-wide collection found name collisions with Connect. Making the new tests a package resolved both. The first complete run passed 7,411 tests.
- Review identified premature result disclosure. A new regression test reproduced it. The host now filters every runner response until approval, including idempotent returns and denied branches. Reviewer evidence remains available. Independent QA rechecked browser and HTTP behavior. The final full run includes this correction.
- Verified attribution on all shipped Python sources. Built a wheel from the final source with the existing build backend in isolation, installed it into a separate target directory and executed the guide outside the checkout.

## Local results

Python 3.12 on macOS, isolated PostgreSQL, local NATS and the existing harness drill enabled. Root tests ran with pytest discovery and project addopts cleared. The seven skips concern conditional broker coverage and absent optional protobuf. Web application tests run separately. Focused counts overlap the other suites.

```text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7412 passed, 7 skipped, 5 subtests passed in 443.43s (0:07:23)
97 passed in 0.56s
122 passed, 101 subtests passed in 7.93s
Studio passed: sign-in, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
Successfully installed maple-oss-2.2.0
Compare the tracking reference with the dispatch log.
completed 72
```

The isolated Web qualification script also exercised local HTTPS, the MCP fixture, the existing extension and the portal. Qwen stayed disabled. This did not rerun the separate three-engine Web Fleet gate. Its [previous Firefox blocker](web-enterprise.md) remains open.

The Chrome driver exercised lost submissions, retries, stale data, reviewer approval, replay, branching and sign-out. Screenshots covered empty, loading or failure transitions, light and dark at desktop and mobile widths, and CSS zoom. Reviewed [a real local reviewer view](agent-harness-studio.png). Manual assistive technology and physical devices remain unqualified.

The independent concurrency probe ran 48 synthetic sessions across eight workers before the disclosure fix. A 16-session concurrent test and a process-loss check also ran in the corrected suite. These are bounded correctness probes. There is no throughput or high-availability claim.

Black, isort, flake8, mypy and Bandit at medium severity and above checked changed Python files. The strict advisory scan covered 72 third-party packages with zero known findings. Local Core and Bot were excluded from the registry comparison. No dependency, publication, model account, external tool authority or deployment was added.
