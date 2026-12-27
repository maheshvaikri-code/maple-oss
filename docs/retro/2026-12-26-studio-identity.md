# Studio identity retrospective • 2026-12-26

Phase 13 added two operator sign-in paths and kept the original development lab. Two full local regression runs each had seven conditional skips. [Evidence](../qa/studio-identity.md) includes the independent review, limitations and rollback path.

## Keep

Exercise the actual browser redirect and server code exchange with a short-lived loopback issuer. Verify revocation on the server independently of browser cleanup. Use controlled clocks for the idle and absolute deadlines. Keep independent database enforcement for approvals.

## Corrected before handoff

- The request limiter returned a status without a retry interval. The HTTP adapter originally treated denials uniformly. The sign-in screen supplied its own wait guidance, so browser checks looked correct. The HTTP test checked the status and omitted the response header. G4 caught the gap. The new assertion on 429 now checks Retry-After, including when the browser is absent.
- Short forms exposed a different canvas color below the form. The body previously grew only around its children. The original dashboard always filled the viewport, hiding that behavior. Horizontal-fit checks could not see the gap. The browser gate now compares the root and body colors and captures each form independently.

## Follow-up

Before provider onboarding, test the site's actual MFA policy, account suspension, key rotation and recovery. Preserve a local-only fixture in CI and keep the site checks separate. Never infer live provider behavior or independent human custody from synthetic roles.
