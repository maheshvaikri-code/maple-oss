# MAPLE Agents · local qualification · 31 December 2026

[Acceptance matrix](../plans/agents-qualification.md) · [SDK guide](../agents.md) · [Code review](../reviews/agents-126.md) · [Independent QA](agents-126-independent.md) · [Security review](agents-126-security.md)

## Work history

1. Defined the Python and Studio boundaries before parallel work on runtime, context and composition. The owner approved an opt-in Python SDK and a local playground with synthetic data, trusted handlers and simulated models. The implementation leaves the singular agent package and browser SDK intact.
2. Tested the existing Studio before integrating the preview. Added server-side runner checks and separate sample data independent of queued results. Covered lost responses, cross-role denial, session cleanup, keyboard operation, stale previews and failures. Both themes were checked at 1280, 1440 and 360 pixels and at 200% CSS zoom in Chrome with reduced motion.
3. The first broad run began while modules were changing. It recorded one failure, 7,447 passes and seven skips. Deeply nested JSON was accepted by the early loader. The integrated loader checks depth before decoding. A separate probe with recursion limit 10,000 accepted depth 32 and rejected depths 33 and 2,000. Tests retain the original invalid case and cover the boundary.
4. Review reproduced duplicated terminal windows in the native chunker for input ending with whitespace. A full memory scope could become unsearchable. Both new regression cases failed before the correction. The SDK trims only the indexed suffix and returns the original scoped records. Independent review confirmed that all 64 records of 1,024 bytes survive reopen and recall. The behavior of direct lower-level chunker callers remains outside this change.
5. Added an inspectable plan and checked returned stage order and citation against the selection. The final review covers the resulting Studio changes. No deployment, publication, remote account, live inference or extension change was involved.

## Reproduce focused checks

Use a Python 3.12 development environment and the repository Playwright installation with Chrome. The Studio check starts a disposable loopback server. The first test line covers both the root SDK tests and the separate app tests.

```sh
PYTHONPATH="$PWD:$PWD/apps/maple-web" python -m pytest -o addopts= -q tests/test_agents_*.py apps/maple-web/tests/test_agent_lab.py
PYTHONPATH="$PWD" python apps/maple-web/agent_lab.py --check
```

Selected local output follows. The 168-test run also included the native retrieval suite. The last line is from the separate Web qualification script. Counts overlap.

```text
73 passed in 0.39s
168 passed in 0.52s
Studio passed: sign-in, playground, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
148 passed, 101 subtests passed in 8.62s
```

Black, isort, Flake8 at 88 columns and Bandit at medium severity and above checked changed Python sources as applicable. Mypy used --ignore-missing-imports for unavailable external stubs. Both JavaScript files passed Node syntax checks.

```text
Success: no issues found in 11 source files
All 257 files have proper license headers
README has all 5 required sections
```

## Installed package and capacity probes

The local wheel used the repository package version and the cached setuptools backend. pip installed it with --no-index and --no-deps into a clean target using the existing development dependencies. An initial import-path check caught source shadowing. The final run used the physical installed directory outside the checkout and verified all five module files byte for byte. The installed SDK ran the three guide examples in order and the README example. All SDK tests ran from a separate copied test directory.

```text
Successfully installed maple-oss-2.2.0
Available 42
71 passed in 0.19s
90 previews, median 0.077 ms, nearest-rank p95 0.125 ms
```

The latency probe timed ten passes over all nine synthetic goal and pattern pairs using perf_counter around the Python preview function. It checked source identity on every call. This measures local in-process fixture overhead only. It excludes inference, networking, HTTP and rendering.

An additional installed-wheel probe issued 64 requests across eight threads, alternating between two tenants. Each tenant had 64 units and each request reserved eight. A barrier synchronized the first eight requests. The quota database was reopened and both subsequent attempts were denied before model invocation.

```text
{'a': 8, 'b': 8, 'denied': 48} 16 provider calls
Both tenant ceilings survived reopen
```

The host owns identity verification, safe handlers, deadlines, storage and disclosure policy. Local SQLite memory is plaintext and single-writer. No cross-host quota, real provider performance, 24-hour soak, Firefox, physical-device or manual assistive technology claim is made. The existing pytest-asyncio fixture scope warning and setuptools license metadata warning remain.

## Root regression

The integrated run began at `c25a97e7` with pytest project defaults cleared, local NATS, a disposable PostgreSQL cluster on a private Unix socket and the harness drill enabled. The seven skips cover two unavailable-driver paths with NATS installed, two conditional transport checks and three missing optional protobuf checks.

```text
7480 passed, 7 skipped, 5 subtests passed in 436.54s (0:07:16)
waiting for server to shut down.... done
server stopped
```

The run was already in progress when the recall correction and the Studio inspector landed. Final-code evidence for those changes comes from the 168-test retrieval and integration run, the installed-wheel tests, the final 73 focused tests and the independent Chrome checks. The broad count excludes the three later regression cases. It is not a second full run of the final commit.
