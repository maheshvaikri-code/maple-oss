# Phase 24 retrospective

- A separate observer caught real standby sequence behavior. PostgreSQL can replay values reserved for future calls. The digest compares the reservation ceiling and sequence configuration while the queue is frozen. Tests exercise physical replication.
- Losing a response during promotion has an ambiguous outcome. The witness persists its claim first. Tests interrupt execution and verify duplicate rejection. The operator must preserve the claim and investigate before attempting another handoff.
- The first KVM job could validate the mount size but could not create its workspace. The mode protected a root-owned directory while the service ran under a dynamic account. Check ownership and effective writability from inside the restricted process before transferring a future kit. Preserve the cap, private mount namespace and owner-only working directory.
- Separate [local and physical results](../qa/studio-multisite.md) from any claim of regional availability. Cold rebuilding pauses service. Future work should measure the period without synchronous redundancy before defining objectives.
