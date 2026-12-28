# Studio 28 · Local verification

27 December 2026, macOS arm64, Python 3.12.16 and Node 24.24.0. [Code review](../reviews/studio-28.md) · [Independent QA](studio-28-independent.md) · [Security review](studio-28-security.md)

## Focused verification

All 40 Studio test modules were run at da1050c with MAPLE_TEST_POSTGRES=1, MAPLE_TEST_HARNESS_DRILL=1 and disposable local databases. This includes the final authorization change and the foreign-workspace assertion.

~~~text
$ python -m pytest -o addopts= -q -rs tests/test_*studio*.py
494 passed in 24.77s
~~~

## Browser matrix

Ran eight local Playwright Chrome profiles from apps/maple-web/tests with the existing dependency set. The entry points were management-studio, studio-workbench, studio-evidence, studio-governance, studio-identity and studio-directory with native, shared and default profiles. No site credentials or live destinations were supplied.

~~~text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
Evidence passed with two workers, replay, scope denial, historical windows, installed operations and visual authoring.
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Scheduler passed with three queued jobs, rejection, pause and resume across managed accounts.
Delivery passed with separate managed accounts, keyboard cancellation, narrow layout and one approved retry.
Agent lifecycle passed with rejection, pause, resume, revocation, rotation and shared redacted history.
Control Center passed with two clusters, scoped history, keyboard, retry, dual approval, export, themes and zoom.
Operations passed with authenticated live sources, scope, trace parents, filtering, stale data, retry, keyboard, themes and zoom.
Native emergency access passed with restricted controls and audited suspension.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Shared directory passed with PostgreSQL, two administrators, managed OIDC, access approval and revocation.
Directory passed: three MFA profiles, PostgreSQL operators, user, role, team, revoke, suspend/reactivate, history, organization, themes, keyboard and zoom.
~~~

The governance suite was expanded at 9953a3d to hold a timeline reply across an input change, force a read failure for each new evidence source and exercise a missing approval hook. The final standalone run produced the following output.

~~~text
$ node apps/maple-web/tests/studio-governance.mjs
Governance passed with scoped correlation, registries, lab lifecycle, routing and verified proposals.
~~~

The gallery includes [Routes](studio-28-routes.png) and [Distributed](studio-28-distributed.png). The test captures both themes with reduced motion at 1440 and 1280 px, 1280 × 720 at 200% CSS zoom, 640 × 360 and 360 px width. Keyboard focus must stay inside the visible viewport when tabbing through the proposal dialog. CSS zoom and reflow approximate browser magnification. Native zoom, assistive hardware and screen reader announcements were not verified.

## Static checks

Black, isort, Flake8 E9/F63/F7/F82 and mypy with explicit package bases and silent import following on 15 changed Python files. Changed JS and MJS files passed Node syntax checks. Diff whitespace checks passed. Security review describes limitations of the cached dependency audit.

~~~text
All done! ✨ 🍰 ✨
15 files would be left unchanged.
0
Success: no issues found in 15 source files
README has all 5 required sections
26 design references verified
postgres (PostgreSQL) 17.12
Secret scan clean across 16 commit(s).
~~~

## Work history

- A Workbench browser run caught an idle claim in the earlier two-worker fixture. A claimant can lose a candidate during concurrent selection. Both initial claims now finish before one additional poll per idle worker. The fixture still fails on repeated idle or any exception. All four collected outcomes, the two worker identities and zero replay additions remain required.
- The first deterministic regression reused a module-scoped PostgreSQL cluster and tried to create the workflows database twice. Replaced that new setup with an isolated claim test and retained the original database integration check. A superseded suite was stopped after collection of the old fixture and its local cluster was shut down.
- Review found an initially enabled proposal action and a vertically clipped zoomed dialog. The final checks require prior validation, invalidate prepared drafts after changes and assert keyboard visibility. A revoked lab author now receives a generic denial before any callback.
- No production resources, remote lanes, hosted CI, external publication, sustained soak or real credential changes were exercised.

## Repository regression

The repository suite started at ff4330d, after the campaign fix and dialog changes. The later authorization response and test changes are covered in the separate 494-test Studio run above. Counts overlap and must not be summed. Used PostgreSQL 17 on a private Unix socket and NATS on loopback with MAPLE_TEST_POSTGRES=1 and MAPLE_TEST_HARNESS_DRILL=1. Coverage was disabled. Pytest warned about the unset default asyncio fixture loop scope.

~~~text
$ python -m pytest -o addopts= -q -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6268 passed, 7 skipped, 5 subtests passed in 376.61s (0:06:16)
~~~

## Final clean checkout

After the scope review, all code and tests were verified together in a separate clean worktree at 679fe50. This supersedes the earlier split regression results. The worktree was clean before and after testing. The same PostgreSQL, NATS and pytest settings applied. All eight Chrome profiles exited successfully. Their output matched the browser matrix above byte for byte. The last commit after this run records evidence only.

~~~text
$ git status -sb
## HEAD (no branch)
$ git rev-parse --short HEAD
679fe50
$ python -m pytest -o addopts= -q -rs
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6269 passed, 7 skipped, 5 subtests passed in 379.17s (0:06:19)
~~~

The 15-file Python check also passed in this worktree. Documentation validation checked relative paths outside fenced examples.

~~~text
README has all 5 required sections
26 design references verified
Secret scan clean across 18 commit(s).
464 local Markdown link targets passed
~~~
