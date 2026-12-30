# README verification · 30 December 2026

Checked the [reader journey](../plans/readme-journey.md) on macOS against 4156b6a4. The final guide at 3d369952 restores the private terminal warning before the launcher and removes the repeated echo exercise. The [independent check](readme-journey-independent.md) covers the earlier revision. The final local reference count also includes HTML image sources and the new navigation links.

## Fresh checkout

Exported the merged source to a fresh directory, created a Python 3.12 virtual environment and installed the editable package without development extras. Ran the doctor, the five Python examples, the offline Harness and Chrome's two-role Workspace exercise. The launcher output stayed private. Selected output follows.

~~~text
{"checks": {"core": true, "evaluation": true, "events": true, "execution": true, "interop": true, "retrieval": true, "server": true, "sessions": true}, "network": false, "ready": true, "status": "SUCCESS", "version": "2.2.0"}
worker Hello, MAPLE!
interrupted []
completed ['Select Reset password.']
Workspace passed: two roles, competing drafts, cited draft, rejection, revision, lost acknowledgment, one approval, recovered receipt, miss, unavailable state, truncated reply, follow-ups, history, metrics, logout.
~~~

With the durable and security extras, PostgreSQL 17 and the Bot package installed, verified the local Harness drill, Time Travel, Enterprise Workspace, Bot, Connect and Observe commands. The Studio launcher expects Enter. Feeding it end-of-file instead raised EOFError in the first automated check. Sending a newline confirmed normal shutdown. Built the Web example in the disposable checkout with the lockfile and ran the Chrome browser suite.

~~~text
Studio launched and stopped on Enter
Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
~~~

## Guide and regression

Checked the final relative paths and anchors, compared heading sets and rendered each Mermaid block with Mermaid 11.12.2 in Chrome under both themes. Ran quick-start languages, release and CI contracts, Harness, invoice guardrails, Mailbox, Observe, Workspace HTTP and Time Travel with local PostgreSQL and NATS. The existing pytest-asyncio configuration warning remained.

~~~text
missing anchors set()
380 local links, errors []
foldouts 14 14
default 17 rendered
dark 17 rendered
README has all 5 required sections
557 passed in 15.71s
~~~

No production systems or hosted model were used. The local checks do not validate every third-party destination, hosted Markdown renderer or deployment environment.
