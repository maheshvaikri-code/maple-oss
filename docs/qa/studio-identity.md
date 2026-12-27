# Phase 13 verification • 2026-12-26

Local macOS arm64 qualification using Python 3.12.16, PostgreSQL 17.12, NATS, Node 24, Playwright and Chrome. Only synthetic identities and disposable databases were used. The reported suites overlap.

## Work history

- b33654f recorded [acceptance](../briefs/studio-identity.md), [architecture](../adr/231-studio-identity.md) and [work packages](../plans/studio-identity.md). The default development session-key behavior is preserved. A shared directory, account recovery service and external provider enrollment are excluded.
- 32c6e2b added the local and OIDC verifiers. Unit checks cover factor verification, concurrent reuse, rolling attempt limits, session deadlines, RSA pinning, claims, expiry and callback correlation. The two modules passed 52 checks together.
- The initial HTTP test collection failed with ModuleNotFoundError for tools._studio_identity. 5d1ae09 supplied provisioning, server enforcement and sign-in UI. Ten transport checks including legacy behavior passed. The first full run against that revision completed with the result below.
- a50d657 added a disposable local HTTPS issuer, the two-role browser path and a required workflow check. The issuer asserts a synthetic MFA result for a test principal. It does not exercise a real provider challenge. A desktop and mobile screenshot review exposed a contrasting strip beneath the login form. The background and viewport alignment were corrected and retested. The login tests now compare the root and body backgrounds.
- 1b5499e closed the 429 retry-header finding. Before correction, test_limit failed because the header was absent. The focused recheck passed. A separate narrow Chrome check submitted six invalid requests to the disposable lab. The sixth response required a 60-second wait. No actual usernames or passwords were used.
- The trial without stdin initially ended with EOFError after printing disposable account details into a private pipe. Sending the documented newline verified clean shutdown.

~~~text
5783 passed, 7 skipped, 5 subtests passed in 304.40s (0:05:04)
Enrollment passed: private PTY, masked input, TOTP confirmation, 0600 file, no plaintext password, operator binding.
Two local accounts with independent setup keys: True
Operator CLI passed: protected local file, PostgreSQL, 4 registrations, author scope, logout, mismatched reviewer refused at startup.
Local browser denials 403 403 403 403 403 429 Retry-After 60, factors cleared, shell hidden, browser stores empty.
~~~

## Reproduce

Follow the [identity guide](../studio-identity.md). The operator smoke used a private PTY to complete enrollment and verify the 0600 file, then a separately provisioned account to launch the CLI against PostgreSQL. An operator role mismatch exited before serving. Supplementary probes ran from temporary files. The committed HTTP tests exercise the same binding and enrollment validation.

~~~sh
python -m pytest -o addopts= -q tests/test_management_studio.py tests/test_studio_{auth,identity,oidc}.py tests/test_gate_workflows.py
cd apps/maple-web
npm ci --ignore-scripts --no-audit --no-fund --engine-strict
node tests/management-studio.mjs
node tests/studio-identity.mjs
~~~

Set MAPLE_IDENTITY_SHOTS to a private folder for 16 pre-login screenshots. Covered 1280, 1440 and 390 pixels, light and dark, reduced motion, keyboard input and 200% CSS zoom. [Password view](studio-local-login.png) and [SSO view](studio-sso-login.png) are from the synthetic run. The browser checks the local password and authenticator, real authorization and token requests over local TLS, server-side code redemption with PKCE, signed ID token, an approved offboarding, removal of the subject, storage, logout and refusal of the previous session. The browser test simulates session loss during an open dialog. The backend tests use controlled clocks for the exact idle and absolute deadlines.

~~~text
Identity passed: local password + TOTP, HTTPS OIDC + PKCE, independent approval, storage, revocation, expiry, keyboard, themes and reflow.
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
~~~

## Regression and review

Selected results from the durable, governance, workflow, application, Web, Designer, Bot and package checks follow. The durable run preceded the test issuer and retry-header change. The broader application run preceded the retry-header change.

~~~text
987 passed in 43.53s
85 passed in 0.72s
governance: 85 distinct passing tests
56 passed in 7.44s
96 passed in 4.24s
applications: 96 distinct passing tests
ℹ pass 105
Chrome passed: real workers, no match, save/reload/restore, clear, export, tie, abort, mobile layout and local requests.
ℹ pass 5
Designer browser walk passed
Ran 94 tests in 1.809s
OK
Chrome passed: local guide, rejected token, Python Bot, token privacy and disabled model without fallback.
All 235 files have proper license headers
All done! ✨ 🍰 ✨
235 files would be left unchanged.
0
Success: no issues found in 235 source files
CHECKS_OK
~~~

[Code review](../reviews/studio-identity.md) · [Independent QA](studio-identity-independent.md) · [Security](studio-identity-security.md) · [Privacy](studio-identity-privacy.md)

The security review used cached advisories for the 24 CI pins. No live provider, hosted CI, site trial, native screen reader, native browser zoom or 24-hour soak was involved.

## Final clean archive

Ran the focused Python command above and the full suite with `python -m pytest -q -o addopts= -rs --tb=short` with JUnit output in an isolated archive of 1b5499e, a private PostgreSQL 17 socket, local NATS and harness drills enabled. Application code matches the final review revision.

~~~text
64 passed in 3.55s
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
5783 passed, 7 skipped, 5 subtests passed in 311.61s (0:05:11)
~~~
