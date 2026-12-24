# Persistent agent pools · Class L

Operators need bounded, continuously polling durable agents that can share
a queue across independent processes. Develop locally and prepare the
three-host trial offline. Keep aroora off. No remote changes, full-rate
soak, new dependency, deployment, VM provisioning or application edits.

- P1. Register 1–32 distinct workers before polling. Refuse invalid settings
  and roll back partial startup without claiming work.
- P2. Continue through idle periods. Drain on stop, withdraw registrations
  and propagate infrastructure failure without retrying ambiguous operations.
- P3. Demonstrate concurrent dispatch, separate process identities and
  queued work surviving pool replacement against disposable PostgreSQL.
- P4. Document trust boundaries, private installation, trial roles, stop
  conditions and independent fencing. Verify a locally built candidate.
