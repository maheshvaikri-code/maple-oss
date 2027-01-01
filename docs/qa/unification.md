# Studio ecosystem qualification · 127–150

Local synthetic scope on macOS, December 31, 2026. [User guide](../studio-ecosystem.md) · [Integration contract](../plans/unified-contract.md) · [Code review](../reviews/unification.md) · [Security review](unification-security.md) · [Independent verification](unification-independent.md).

## Coverage and limits

| Phases | Exercise | Boundary |
| --- | --- | --- |
| 127–130 | Discover 50 entries by effective role, search, navigate, inspect standalone paths, compare normal and unified sessions | Static registration, no remote probes or arbitrary plugin loading |
| 131–136 | Configure and run the agent, enforce lookup selection, manage prompt revisions, ingest, search and recall | One shared synthetic agent. Simulated routing and existing extension inspection |
| 137–139 | Open Routes, Builder and run history, exercise slot loss, replay, branch and compare | Existing graph surfaces and simulated pool placement. Separate synthetic history |
| 140–142 | Inspect channel contracts, check local application fixtures, withhold team release, correlate score and usage | No live service, federation or tool delivery |
| 143–145 | Deny reviewer writes, separate approvals, change quotas, stage, test, revert and verify a restored copy | Disposable bindings, one staging slot, one prior configuration. No installation writes |
| 146–147 | Interactive CLI, API and browser operations, role views and keyboard access | Private loopback and desktop Chrome with responsive emulation |
| 148–150 | Concurrent revision contention, stale tab, failure state, limits, validation, standalone and regression checks | Local qualification. No production performance or accessibility certification |

## Reproduction

Use the prerequisites and import paths in the [guide](../studio-ecosystem.md). Run the tests from the root with the repository's Playwright installation in apps/maple-web. For the root regression run use disposable PostgreSQL and NATS, MAPLE_TEST_POSTGRES=1, MAPLE_TEST_HARNESS_DRILL=1, MAPLE_PG_USER, MAPLE_PG_DATABASE, MAPLE_PG_SOCKET, MAPLE_PG_PORT and MAPLE_NATS_URL pointing only to those fixtures.

```sh
python -m pytest -o addopts= -q tests/test_studio_{intelligence,catalog,exercises,ecosystem}.py
node apps/maple-web/tests/studio-ecosystem.mjs
node apps/maple-web/tests/management-studio.mjs
node apps/maple-web/tests/studio-workbench.mjs
node apps/maple-web/tests/studio-governance.mjs
node apps/maple-web/tests/studio-evidence.mjs
(cd apps/maple-web && python tests/web_qualification.py)
python -m pytest -o addopts= -q -rs
```

The local Chrome run checked light and dark at 1440, 1280, 640 and 390 CSS pixels with reduced motion, plus 200% CSS zoom. A first full-page image repeated compositor tiles on macOS. Capturing each viewport separately removed the artifact. Review of [light](unification-light.png) and [dark](unification-dark.png) views led to a balanced two-column agent form with a single column on phones. The terminal check used a private pseudo-terminal and verified no key echo. The 24 example command bodies were read from the guide and submitted in order.

## Evidence

```text
73 passed in 1.06s
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, loading, failure recovery, themes and reflow
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
148 passed, 101 subtests passed in 8.55s
Terminal CLI: 3 examples passed, key absent from output
Documented examples: 24 HTTP commands, revision 25
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7556 passed, 7 skipped, 5 subtests passed in 450.98s (0:07:30)

```

A follow-up exercise measured the loopback API with the test StudioData binding and a real Lab, four clients and 200 reads. This sample excludes PostgreSQL policy latency. It is a regression observation for one machine. The full-suite count precedes the extra journal regression. The focused rerun includes that case.

```text
Loopback catalog, 4 readers, n=200, p50=2.03 ms, p95=2.39 ms, max=4.59 ms
256 successes, 32 audit entries, command 257 HTTP 409, discovery still available
74 passed in 1.16s
```

The changed Python files passed Black, isort, Flake8 (100 columns) and mypy with explicit package bases, silent imported modules and missing imports ignored. Bandit at medium severity found no issue in the product or launcher. It flagged two path literals in negative tests for rejected caller-supplied paths. Both fixtures are intentional. No scanner rule was disabled. Local checks do not replace release dependency advisories, a live integration trial or a long soak.

## Recovery recheck at dbcfae10

The pre-fix Chrome run selected Knowledge, entered a note and encountered a stale revision. After refresh the heading unexpectedly changed to Agents SDK. The corrected view refreshes its scoped directory in place. The test checks the retained note and exercises a second failure by dropping the reply after a successful server write. Exactly one write reached the route and discovery showed revision 25. The original Studio suite also ran again after the change.

```text
Studio ecosystem passed · 50 entries, 24 operations, conflict, reviewer, 22 shortcuts, lost reply, loading, failure recovery, themes and reflow
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```
