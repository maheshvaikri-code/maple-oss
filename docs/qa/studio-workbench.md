# Management Studio Workbench qualification

Local macOS, Python 3.12, PostgreSQL 17 and loopback NATS. [Guide](../studio-workbench.md) · [Code review](../reviews/studio-workbench.md) · [Security](studio-workbench-security.md) · [Independent QA](studio-workbench-independent.md) · [Scope](../reviews/studio-workbench-scope.md)

## Python regression

Ran pytest with repository coverage defaults cleared and PostgreSQL enabled on disposable clusters. The first cluster's socket directory was too permissive. The runtime refused the connection as designed. The second cluster used a mode 0700 directory. The third run at f24bedc added the new evaluation and optional Bot tests plus MAPLE_TEST_HARNESS_DRILL=1. Seven skips cover two unavailable driver-error cases, two non-enforcing transports and three protobuf tests without protobuf installed. Pytest emitted an asyncio fixture loop scope deprecation warning. No new dependency or skipped assertion was introduced.

```text
6021 passed, 16 skipped, 219 errors, 5 subtests passed in 328.60s (0:05:28)
6240 passed, 16 skipped, 5 subtests passed in 366.93s (0:06:06)
6251 passed, 7 skipped, 5 subtests passed in 380.95s (0:06:20)
```

After the lab refusal and queue refresh correction in 5ea5299, reran the entire Studio subset with MAPLE_TEST_POSTGRES=1, including history and the standalone credential tests. Ran Black, isort, Flake8 E9/F63/F7/F82 and mypy on all twelve changed Python files. JavaScript module syntax, README sections, design checks and 569 relative document links also passed.

```text
476 passed in 21.21s
All done! ✨ 🍰 ✨
12 files would be left unchanged.
0
Success: no issues found in 12 source files
```

## Final Chromium matrix

Ran management-studio, studio-workbench with the local Bot source, studio-identity and studio-directory in native, shared and single-directory modes. Used the adjacent checkout's existing locked Playwright installation via a temporary symlink. No provider requests or remote hosts. The initial shell loop passed flags with leading spaces and repeated single-directory mode. The final run used explicit arguments and verified all profiles. A separate check compared scroll and viewport widths at 200% CSS zoom and at 390 pixels. This is a reflow simulation, not native OS magnification.

```text
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
Workbench passed with independent approval, replay refusal, uncertain effects, history, graph, Harness, Connect and mailbox.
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
Graph lab 1280 2 1280 1280
Graph lab 390 1 390 390
Run history 1280 2 1280 1280
Run history 390 1 390 390
Evals & Observe 1280 2 1280 1280
Evals & Observe 390 1 390 390
Connect 1280 2 1280 1280
Connect 390 1 390 390
Mailbox 1280 2 1280 1280
Mailbox 390 1 390 390
Web report 1280 2 1280 1280
Web report 390 1 390 390
Recovery 1280 2 1280 1280
Recovery 390 1 390 390
Eval lab 1280 2 1280 1280
Eval lab 390 1 390 390
```
