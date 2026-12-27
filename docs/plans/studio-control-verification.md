# Control Center verification plan

| Area | Checks | Evidence |
| --- | --- | --- |
| Storage | Reopen, process boundaries, permissions, roster and rules mismatch, time rollback, bounded windows and contention | Store and integration tests |
| Thresholds and coverage | Exact threshold, one below, critical, recovery, unknown, partial retention, integer precision, overlap and missing minutes | Metrics tests |
| Notification delivery | Deduplication, recurring warning, critical transition during mute, recovery, bounded JSON export without trace identifiers | Store tests and native browser |
| Control boundary | Existing session and origin checks, wrong role, read-only downgrade, missing directory, forged cluster, expiry, replay and two members | HTTP tests and native browser |
| Fleet | Two isolated runtime sources, one tenant and workspace. Partial failure does not overwrite peers | Private PostgreSQL and SQLite |
| Usability | Light, dark, 1280, 1440, 390, 2× CSS zoom, reduced motion, keyboard, focus, loading, stale, retry, confirmation and download | Playwright and screenshot inspection |
| Release | Static analysis, scope and independent reviews, clean Git archive regression, withdrawal instructions | QA and release notes |

No remote client or external notification test is authorized for this lab. Use synthetic account profiles only.
