# Studio capability and theme verification

Private qualification · 27 December 2026 · [Brief](../briefs/studio-capabilities.md) · [Inventory](../studio-capabilities.md) · [Code review](../reviews/studio-capabilities.md) · [Security](studio-capabilities-security.md) · [Independent QA](studio-capabilities-independent.md)

## Verification history

- The existing ignore rule covered the folder but one file remained tracked. Removed it from the index only. Checked `git ls-files website` returned no paths, the local README remained and `git check-ignore -v website/README.md` reported the rule at line 175.
- Verified 26 pinned design references. The optional Impeccable launcher and Graphify were unavailable. Used the Markdown guides, direct source inspection, repository Playwright 1.61.1 with installed Chrome and disposable PostgreSQL 17. Reused the installed modules from a checkout with an identical lockfile. No new dependency, production login, hosted lab or remote service was used.
- The first new theme test raced a browser media change. Waited for the expected theme before pressing the toggle. Reviewed light and dark screenshots at 1280 and 1440 pixels, narrow mobile and 200% CSS zoom. Differentiated successful outcomes from the red-orange action accent. See the [light](studio-capabilities-light.png) and [dark](studio-capabilities-dark.png) views.
- Reordering a snapshot originally changed the keyboard target from Atlas to Delta. The new test now follows the same agent and workflow across reorder and checks Clear filters focus. An independent insertion test also passed. A second finding concerned focus passing to a different identity after offboarding. Focus now returns to the main region and repeated Enter leaves both other identities in the draft. Both reviews recorded superseding approvals.
- An early shell wrapper stopped on an unset empty argument array before the single-directory case. Ran it separately, corrected the local wrapper and repeated the whole browser matrix from the final source archive. The screenshot captures use synthetic data.

## Recorded output

Focused Python command `python -m pytest -q -o addopts= tests/test_management_studio.py tests/test_studio_*.py`, followed by the full suite with loopback NATS and disposable PostgreSQL at 185359e. Both used Python 3.12 and emitted a pytest-asyncio configuration deprecation warning. Coverage was disabled.

```text
436 passed in 22.07s
SKIPPED [2] tests/broker/test_broker_config_fidelity.py:276: nats driver is available here; the swallowed-error path is unreachable
SKIPPED [2] tests/broker/test_broker_conformance.py:315: transport does not claim to enforce security policy
SKIPPED [1] tests/core/test_serialization.py:156: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:174: protobuf is not installed
SKIPPED [1] tests/core/test_serialization.py:182: protobuf is not installed
6211 passed, 7 skipped, 5 subtests passed in 379.61s (0:06:19)
```

The only changes between that archive and 1b3cdaa were the client focus fix and its browser test. The final verified source archive SHA-256 and browser output follow. Ran the management-studio, studio-identity, and studio-directory scripts in apps/maple-web/tests. Directory ran with --native, --shared and then no flags.

```text
8fd53766ec3b9f65fcb55038abf9494827ee1055649b8f9fe6b132964afc3a2f
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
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
```

## Logo kit follow-up

Studio embeds the horizontal on-dark vector from the supplied MAPLE kit once and reuses it on two charcoal surfaces. Compared the SVG groups with the kit after normalizing whitespace between tags. Geometry and colors match. No external request, font, website checkout or content security policy change is needed.

The first check exposed a generic 18px icon height. After correcting the aspect ratio, visual inspection at 390px found vertical wrapping of the account name. Reproduced it with an assertion before bounding the compact header column. Reviewed updated desktop captures and the corrected narrow header. The browser now checks accessible logo visibility, rendered size, aspect ratio and role wrapping.

```text
11 passed in 0.21s
Studio passed: PostgreSQL, roles, offboarding, approval, audit export, retry, keyboard, themes, zoom and reflow.
```

All five browser runs passed again with the embedded artwork, including identity, native emergency access, shared directory and standalone directory. Independent review also verified the viewBox and all 17 group and path elements.
