# Phase 6 · Enterprise Hardening

The product owner named the phase. The controls below are the proposed
engineering breakdown. The first increment verifies existing contracts
under failure. No new identity provider, cloud deployment, runtime service
or change to the public API is required.

## Initial acceptance tests

| ID | Expected result | Evidence |
| --- | --- | --- |
| EH1 | A committed workspace revocation blocks new reads, writes and incoming transfers. A separate authorized workspace remains usable. | PostgreSQL coordination tests |
| EH2 | A successor recovers ownership from the database without a notification. Former owners cannot advance the checkpoint. Audit rows identify the login and version for every successful change. | Same-key isolation and lost-notice test |
| EH3 | The secure channel refuses invalid Unicode in nested field names and values on both endpoints. Valid supplementary characters survive. | Offline and mutual TLS tests |
| EH4 | Missing fencing, missing receipt evidence and inconsistent replay positions block recovery recommendations. | Physical standby and operator report tests |

Keep the existing database transaction as the authorization boundary.
A cached role check would miss committed revocations. Do not equate a
transport session with continuing workspace access. Test using synthetic
database logins, a fresh workspace per test and a dedicated broker.
Validate decoded strings at the secure envelope boundary because a valid
UTF-8 byte stream can contain JSON escapes for unpaired surrogates.
Keep ordinary Agent and mailbox parsing unchanged.

## State continuity

The [state continuity plan](state-continuity.md) scopes the next eight
workstreams. Start with trusted workspace data, retained requests and
authorized takeover. The [recovery drill](../state-continuity.md) checks
what survives process loss and a cold backup restore.

## Remaining enterprise controls to verify before promotion

1. Identity owners should exercise certificate rotation, emergency
   revocation of active sessions, privileged role reviews and recovery of
   orphaned checkpoints. Confirm revocation behavior for in-flight work.
2. Data owners should define tenant boundaries, classification, retention,
   legal holds, backup expiry and tested restoration for each store.
3. Security operations should collect denied actions and privileged changes
   in independently protected audit storage. Verify attribution, integrity,
   delivery failure alerts and redaction. A checkpoint history alone cannot
   attest every administrative action.
4. Operations should measure recovery and data loss on independent hosts
   during partitions, stale-primary return and controlled failover. Agree
   recovery targets before evaluating them. Exercise rollback and capacity.
5. Release engineering should verify hosted CI, provenance, dependency
   inventory and the deferred full-rate soak against a frozen candidate.
   Link evidence to the exact version under review.

Track [risks](../risk/register.md) separately. These checks do not establish
compliance certification. Roll back the initial code change by returning to
the prior local wheel only in a controlled lab. Keep sensitive traffic
paused if the previous version cannot enforce the required checks.
