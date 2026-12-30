# Phase 47 · Workspace qualification

Base 706b6dd8. The private application checks ran on macOS against a clean archive of d5ed767b with the existing Playwright lockfile and an offline npm cache. The guide and review records were updated afterward. See [independent QA](workspace47-independent.md), [security](workspace47-security.md), [code review](../reviews/workspace47.md) and the [operator walkthrough](../workspace.md).

## Recovery checks

The committed [process-loss test](../../tests/test_workspace_restart.py) kills its own private launcher after submission and approval. It checks a new listener rejects old keys, still shows the pending draft, rejects repeat approval, returns the same receipt after restart and never puts keys in the store. The [storage tests](../../tests/test_workspace_persistence.py) cover locking, unsafe paths, corrupted state, competing turns and failed replacement.

A separate Playwright run on the real listener used two linked questions, edited the reply, confirmed the saved mode, killed the launcher, signed in as reviewer with a new key, approved, killed the launcher again and compared the author receipt and history. The [author screenshot](workspace47.png) contains only synthetic text.

~~~text
Author submitted revision 3
First restart recovered pending review with fresh metrics; approval recorded
Second restart recovered matching receipt and author history
~~~

In two additional disposable stores, a child process exited inside the approval save immediately before or after the actual atomic replacement. Each run started from a pending revision. The parent reopened the store, approved only if still pending, checked conflict on a repeat after completion and reopened again to compare receipts. This exercises process loss. It does not simulate power loss, failing media or distributed failover.

~~~text
before replacement: pending 2
stable receipt on next open
after replacement: completed 3
stable receipt on next open
~~~

A capacity drill filled 50 threads with eight 500-character Unicode questions each, submitted 1,500-character edits and approved every thread. The reopened author view matched the original. The reviewer view held 50 different receipts. Wall time is one local measurement.

~~~text
Recovered 50 threads, 400 runs, 50 unique receipts, rejected thread 51
Bytes: 3340715 Seconds: 4.38
~~~

## Official client

Using the isolated TypeScript @ag-ui/client 1.0.9, HttpAgent.runAgent handled the initial question. HttpAgent.run carried an explicit parentRunId and a fresh single user message for the second turn. The probe checked both snapshots and the handbook result. A separate probe exercised the existing /agent endpoint. Neither SDK installation nor an external provider is needed to run Workspace.

~~~text
RUN_STARTED TOOL_CALL_START TOOL_CALL_ARGS TOOL_CALL_END TOOL_CALL_RESULT TEXT_MESSAGE_START TEXT_MESSAGE_CONTENT TEXT_MESSAGE_CONTENT TEXT_MESSAGE_END STATE_SNAPSHOT RUN_FINISHED
HttpAgent 1.0.9 verified two linked runs, handbook tool result and both snapshots
RUN_STARTED TEXT_MESSAGE_START TEXT_MESSAGE_CONTENT TEXT_MESSAGE_CONTENT TEXT_MESSAGE_END RUN_FINISHED
HttpAgent 1.0.9 received the expected assistant answer
~~~

## User interface and applications

Selected output from bash tools/check_applications.sh follows. An initial development test miscounted five failures in nine calls as six. The test now checks intermediate counts and separately submits a forbidden author approval to exercise the sixth error. The original Phase 46 endpoint remains covered.

~~~text
96 passed in 3.97s
ℹ tests 105
ℹ tests 3
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
90 passed in 1.25s
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
ℹ tests 5
Designer browser walk passed
~~~

Inspected the desktop flow and mobile history in Chrome with reduced motion. Separate viewport captures avoid repeating the header in a tall mobile screenshot. A local axe-core 4.14.1 scan of WCAG A and AA rules through 2.2 reported these violation lists. This is sampled automation, without assistive technology certification.

~~~text
signin []
compose []
draft []
alternate []
mobile []
signin []
review []
conversation []
conversation-small []
~~~

A separate temporary Chrome profile with native default zoom set to 200% covered sign-in, draft, history and pending review. Each line lists inner width, outer width, device pixel ratio and document width.

~~~text
640 1280 2 640
640 1280 2 640
640 1280 2 640
640 1280 2 640
~~~

## Static checks

Black, isort, Flake8, mypy and Bandit checked the eight changed Python files. The local documentation check resolved files and anchors and rendered the diagrams in Chromium.

~~~text
8 files would be left unchanged.
0
Success: no issues found in 8 source files
All 239 files have proper license headers
README has all 5 required sections
11 guides 657 links 43 diagrams errors []
default 43 processed
dark 43 processed
Secret scan clean across 9 commit(s).
~~~

No hosted CI, remote machines, external delivery, production identity, deployment or 24-hour soak was included. Current dependency advisory checks remain a hosted gate.

## Repository regression

Ran python -m pytest -o addopts= -q -rs with the Harness drill enabled and disposable PostgreSQL and NATS. The changed Python code was committed at a173f9fc and remained unchanged throughout. The application suite separately ran the final browser test. Pytest emitted the existing asyncio fixture loop scope deprecation warning.

~~~text
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
7028 passed, 7 skipped, 5 subtests passed in 445.36s (0:07:25)
~~~

A second environment with protobuf and without the NATS driver covered five conditional skips in the serialization and broker configuration files. The two remaining cases only apply to transports claiming security policy enforcement.

~~~text
51 passed in 0.29s
~~~
