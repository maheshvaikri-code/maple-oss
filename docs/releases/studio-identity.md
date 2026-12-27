# Phase 13 • Local release checklist

Runtime candidate 1b5499e on feat/studio-identity. The changes are internal source-checkout tools. No SDK signature, database migration, published version, tag or external rollout. See [operator instructions](../studio-identity.md), [QA results](../qa/studio-identity.md) and [decision](../adr/231-studio-identity.md).

## Preflight

- Use a trusted POSIX workstation and one independently provisioned operator per process. Confirm the correct tenant, workspace, PostgreSQL login and role. Use separate reviewers.
- Keep development keys and lab issuer fixtures out of enterprise operation. Verify terminal privacy, protected directory permissions, backup expiration and retirement of obsolete credentials.
- Before site use, approve provider processing, verify the provider's MFA and recovery policies, test key rotation and subject revocation, refresh dependency advisories, run hosted CI and validate the supported browser and assistive technology matrix.

## Rollback

Stop the affected process to invalidate sessions and in-flight authorization requests. Revoke compromised provider access and database privileges separately. Verify whether pending policy changes committed before retrying. Use the existing independent approval CLI if necessary. Do not silently switch enterprise users back to key authentication. A separate checkout of 8b31e32 can restore the previous development lab without changing stored data. Restore enterprise operation only when the identity file and provider pins have been verified.
