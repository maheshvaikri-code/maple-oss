# Distributed agents · local release readiness

This changeset stays under Unreleased. No version bump, external deployment,
merge, tag or publication was requested. Release promotion remains on hold.

The [review](../reviews/distributed-agents.md) and [QA evidence](../qa/distributed-agents.md)
cover the five [brief criteria](../briefs/distributed-agents.md). The
[security verdict](../qa/distributed-agents-security.md) covers a trusted
network only. Address the recorded dependency audit findings and repeat
verification on the release commit before promotion. Use a supported
OpenSSL environment for release verification. Test separate physical hosts
before claiming physical multi-host verification.

Operators can continue using the in-memory or file transport. To roll back
the distributed example, stop both processes and restore the previous
checkout. Do not assume queued messages or pending calls survive exit.
