# Mac and KVM qualification · Class L

Run a bounded synthetic MAPLE trial on the designated KVM and Mac only.

- K1. Extend offline host preflight to matching PostgreSQL 18 toolchains,
  preserving 17 and rejecting mixed versions. Keep three-host checks strict.
- K2. Exercise authenticated durable messaging from one login to a distinct
  recipient using independent processes. Require matching IDs, reply and
  duplicate suppression. Verify refuses wrong identity and incorrect content.
- K3. Test the pinned build on Linux Python 3.14 and PostgreSQL 18. Verify
  recovery of queued work after isolated database restart, denial with
  invalid credentials, exact results and idempotent replay across hosts.
- K4. Report observed resource and timing measurements and verify cleanup.
  No local Linux operations, public ports, existing database access, service
  restarts outside the lab, host package changes, full-rate soak or release.
