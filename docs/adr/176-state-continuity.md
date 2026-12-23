# ADR-176 · Recover records from the authority

Retain PostgreSQL as the authority. Core NATS may accelerate notification
but cannot restore a missed publication. A second queue or identity store
would add a second commit boundary. Use opt-in modules with explicit
installation and no new dependencies. Do not change legacy Agent routing.

Session state is shared within one trusted coordination workspace. A
bounded transcript with explicit capacity errors avoids silent removal
of history. Request bodies belong only to the two authorized participants,
so do not place them in workspace-wide memory. Require a dedicated
worker capability named continuity_mail and bind participants to the
database session identity. Grant after explicit installation. Validate
permissions inside every database operation, including replay and polling.
Keep identifiers, message sizes and returned page sizes bounded.

For orphan recovery require a preconfigured successor for the key and owner,
current authority and committed loss of the owner's coordination capability.
Time, missed heartbeats and transient transport errors are insufficient.
Use an atomic version check and an explicit administrative rule, never a
second workflow scheduler. Automatic recovery only occurs on a worker scan.
No authority over external actions follows from a database transfer.

Data owners must restrict workspace membership, retain request keys and
versions throughout recovery, and protect backups. Keep bodies out of logs.
Operators and schema owners are trusted. Grant revocation tests address new
transactions. Independent audit, active session termination and physical
host fencing are separate controls. Use versioned additive stores, no
automatic purge. Decommission by draining these features and keeping
the matching SDK available for reconciliation.
