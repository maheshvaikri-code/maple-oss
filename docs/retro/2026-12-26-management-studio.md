# Phase 12 retrospective • 2026-12-26

The local milestone covers browser surfaces and a loopback operator console. The [verification record](../qa/management-studio.md) records the two regression runs, seven conditional skips, independent review findings and the limits of this lab. No production or external release occurred.

## What changed after review

- A valid 19-digit expiry exceeded JavaScript's safe integer range. The browser parsed a rounded value, the diff reused that value, the confirmation still referred to the original record, the fixture used ordinary dates and the contract lacked a browser precision check. The transport now checks the full structure on both sides of the operator boundary. Keep the maximum-safe and first-unsafe cases in the HTTP suite.
- A background timer started with the page, ran without a session, received a denial and could take focus. The original tests signed in immediately. The controlled-clock check now exercises an idle login. Use the same unauthenticated wait when adding polling to another surface.
- Saving pictures gave Chrome time to switch themes. Without that delay the assertion observed the previous theme. The test now awaits the theme state directly. Keep the no-capture path in application CI.
- Tall captures repeated earlier pixels. Smaller windows shifted the defect. A gradient probe showed the offset matched space reserved by headless Chrome on macOS after a resize. The helper now pads the native window without changing document width or height. Verify scroll restoration and boundary pixels when upgrading the browser.

## Follow-up

Keep design references pinned and review checksum changes explicitly. Pair the automated keyboard walk with native zoom and screen-reader sessions before wider rollout. Do not infer production readiness from disposable role separation or static screenshots.
