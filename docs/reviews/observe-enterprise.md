# Phase 8 · independent review

Base 6231524. Three fresh reviewers checked cc7aa29 against the [brief](../briefs/observe-enterprise.md) and [ADR 197](../adr/197-observe-controller.md). All passed 2f33904 after corrections.

- G4 major. Short retention prevented a valid one-hour request because opening the dashboard required a successful 24-hour query. The reviewer reproduced HTTP 400 and 200 with the same token. The login view now exposes window selection and distinguishes unavailable history from invalid credentials. Confirmed in Chromium with a 12-hour replay floor.
- G5 security low. Bearer lookup used direct dictionary lookup. Each authentication now checks all configured candidates with secrets.compare_digest and no early exit. The regression counts both authentication passes. The reviewer confirmed no dependency changes or matching secret patterns. The npm advisory check used cached data only.
- G5 QA. All 15 focused Python checks and the Chrome scenario passed independently. Two PostgreSQL tests skipped in the isolated QA environment ran successfully in the parent qualification. Added the [operator guide](../../apps/maple-web/ENTERPRISE.md) before handoff.

```text
Ran 15 tests in 0.037s

OK
Enterprise Chrome passed: browser download, signing, two producers, replay, two tenant sessions, synthetic metering, regression alert, close and isolation.
```

The independent project reviewer approved e0c0376 for local handoff after checking the scope, recorded QA and clean diff. No external release.
