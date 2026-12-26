# Enterprise operations retrospective · 2026-12-26

The [brief](../briefs/enterprise-operations.md) has local implementation and [verification evidence](../qa/enterprise-operations.md). External multi-host work remains a separate monitored gate under the [candidate decision](../releases/enterprise-operations-candidate.md).

## Lessons

- A Web adapter had a distinct response-writing method. The live HTTP assertions caught inaccurate status reporting. Keep checks on the wire and inside the recorder.
- SQLite can ignore a write without raising an exception. Requiring affected-row counts kept rollover and charging atomic under the injected failure. Validate the full shared document before changing windows, including unrelated identities.
- Context inheritance linked nested requests across trust domains. Boundary-specific inheritance and recorder binding now have isolation tests.
- Collection failed when two suites shared a test basename. A temporary packaging helper also shadowed a standard library module. Keep isolated wheel test directories free of helper modules and check the actual import location.

Use real multi-host exercises before making availability claims. No change to doctrine proposed.
