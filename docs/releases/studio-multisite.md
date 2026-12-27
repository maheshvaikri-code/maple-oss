# Phase 24 • Private qualification

Branch `feat/studio-multisite` extends the Phase 23 baseline 49f76d4. No version change, public API, installed service, database migration, package publication, push or merge. See the [operator guide](../studio-multisite.md), [results](../qa/studio-multisite.md) and [changelog](../../CHANGELOG.md).

## Decision boundary

The local code candidate aea08b3 ran on disposable PostgreSQL 17. The [physical trial](../qa/studio-multisite.md#final-three-host-handoff) passed once on PostgreSQL 18.7 with [independent site review](../qa/studio-multisite-site-review.md). Both database instances were temporary. The separate site lab requires affirmative operator monitoring for each KVM unit. A rehearsal fence never authorizes another guest's promotion. See the work history for the disposition of each attempt. Keep production failover disabled. No geographic independence, production fencing, live capacity guarantee, 24-hour soak or exactly-once effects were qualified.

## Withdrawal

Stop admission first. End only the identified lab processes under the operator's control. Check their exit independently, keep uncertain state isolated and retain sanitized evidence. Never start an old writer or remove a witness record to retry. For code rollback use the prior private tools at 49f76d4 in a clean checkout. Existing application data needs no rollback. A package release would require separate review, exact release-commit CI and publication approval.
