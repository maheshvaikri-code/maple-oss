# Phase 23 • Private qualification

Candidate 33e256f on feat/studio-recovery. This adds private operator tools and preserves the existing public SDK and package version. See the [guide](../studio-recovery.md) and [evidence](../qa/studio-recovery.md). No external publishing, merge, release tag, installation on another host or production rollout.

## Operating limits

Use an unprivileged trusted POSIX account, private archive parent, independently trusted digest and PostgreSQL 17. This is supervised recovery of pure arithmetic workloads in a disposable lab. It does not establish physical gateway independence, production database fencing, untrusted worker isolation, exactly-once external effects, an uptime objective or 24-hour reliability.

## Withdrawal

Stop the drill and verify worker and server exit. Inspect any retained lab directory before cleanup. Never start its original database timeline. Return to c6c73cf for prior behavior. The exercise requires no migration or rollback of an existing database. The monitored trial used disposable Linux worker processes with a Mac supervisor. Another KVM job requires a fresh monitoring window.

## Decision

The [scope reviewer](../reviews/studio-recovery-scope.md) cleared 33e256f for private synthetic use. The tested archive was also used for the monitored trial. Subsequent commits contain evidence and process records only. Public release, production promotion and a full-site outage exercise require separate decisions.
