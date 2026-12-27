# Phase 15 • Local release checklist

Candidate c322963 includes the [guide](../studio-hardening.md), README and Unreleased changelog. Internal opt-in tools only. No published artifact, tag, SDK version bump or external change. See [test evidence](../qa/studio-hardening.md) and [scope review](../reviews/studio-hardening-scope.md).

## Before use

- Use isolated synthetic identities. Check service account privileges, tenant pinning, private configuration, separate administrator custody, synchronized clocks and current independent checkpoint. No public endpoints.
- Start from an empty, dedicated test database. Verify a grant requires a separate administrator and the next request fails after revocation. Monitor image growth. Leave enough capacity to record emergency changes.
- Test integrity failure and recovery into an isolated database with sessions, grants and pending approvals cleared. Recover only after the original is fenced and the witness is independently verified.

## Rollback

Stop all Studio, administrator and provisioning processes and isolate the shared store. Revoke service access where appropriate. Retain evidence under restricted custody. Check committed PostgreSQL policy state independently before retrying anything. Prior commit feee221 supports separate local development. Never point its file mode at a backup or use local mode to bypass shared revocation. Recover by reconciling the latest witnessed backup using the documented fresh-destination process.

## Outstanding site gates

Independent human approval of processing, retention and deletion across backups, WAL, audit and profile files. External audit custody, key rotation, administrator enrollment and revocation controls, image capacity safeguards, multi-host network and recovery qualification, approved provider compatibility, accessibility matrix and current hosted release checks remain outstanding. The 24-hour soak remains deferred.
