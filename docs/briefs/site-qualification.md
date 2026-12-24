# Site qualification · Class L

Continue enterprise hardening after ADR-178. Prepare a Mac observer,
local Linux primary and cloud Linux KVM standby. This allocation is
provisional until real network and storage constraints are verified.

- S1. Prove a synthetic client and independently launched worker can
  submit, process, replay and verify the same receipt and result. Detect
  wrong identities, absent work and bad results without resubmitting
  during verification. Test locally with PostgreSQL.
- S2. Persist externally anchored audit batches under independent custody.
  Detect interrupted writes, missing or altered batches, unsafe paths and
  competing writers. Respect holds and verify readable archives. No purge.
- S3. Collect minimal nonsecret per-host preflight reports and reject
  missing, duplicated, stale, incompatible or mixed-build inputs before
  staging a three-host exercise. No SSH or machine changes.
- S4. Verify all components and deliver a local kit with a runbook. No
  production traffic, new dependencies, role provisioning outside test
  fixtures, deployment, live promotion, external access or 24-hour soak.
