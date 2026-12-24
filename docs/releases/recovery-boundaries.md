# Recovery drills · private qualification at 76f0ba5

[Evidence and commands](../qa/recovery-boundaries.md) ·
[Code review](../reviews/recovery-boundaries.md) ·
[QA](../qa/recovery-boundaries-independent.md) ·
[Security](../qa/recovery-boundaries-security.md)

The three drills are developer tools run from a checkout. They do not
install a daemon, change MAPLE runtime behavior, alter an existing database
or require new dependencies. The previous runtime kits remain unchanged.
Rollback consists of discontinuing these isolated exercises. Do not
restart a former primary. Retain the private records for reconciliation.

No production release or automatic site promotion approved. The lab
cannot certify physical power survival, administrator independence or
24-hour capacity. Keep the operator's [endurance gate](../qa/durable-load-audit.md)
separate from the two-minute development profile.
