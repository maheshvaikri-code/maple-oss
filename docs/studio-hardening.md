# Shared Studio identity administration

Phase 15 adds an opt-in PostgreSQL directory for trusted Studio processes. The local [Phase 14 directory](studio-directory.md) remains available unchanged. This qualification uses synthetic identities only. Use temporary local services and an unrecorded terminal.

## Try an independent approval

Use a POSIX account without root privileges, Python 3.12 with SQLite serialization, the repository security and durable dependencies and PostgreSQL 17 tools on PATH. From the checkout run

~~~sh
python -m tests.studio_lab --shared
~~~

The lab starts private PostgreSQL, four Studio endpoints in the lab harness and a disposable HTTPS test issuer. Use a separate browser profile for each URL. For the author and both administrators, enroll the printed setup keys in a test authenticator (six digits, SHA-1, 30 seconds), then enter the password and current code. The reviewer uses **Continue with single sign-on**. The automated browser test pins the lab issuer certificate for its private Chromium process. An ordinary browser may reject this disposable issuer. Keep certificate verification enabled.

1. As **administrator**, open **Users**, add a synthetic account and select **Assign access**. Choose an existing role and a test PostgreSQL login. Submit the request.
2. Open **Approvals**. The submitting administrator can inspect the request. Only a different administrator can decide it.
3. In the **approver** profile, refresh **Approvals**. Check the organization, workspace, current access and proposed assignment. Approve or reject and confirm. A grant never creates a PostgreSQL login or overrides its database permissions.
4. Refresh the first profile and inspect **Security history**. To test immediate revocation, suspend the signed-in author and refresh the author workspace. Reactivation requires a fresh sign-in.
5. Press Enter in the terminal to end the disposable lab. Remove the test authenticator entries.

[Pending request](qa/studio-pending.png) · [Review dialog](qa/studio-confirm.png) · [Verification](qa/studio-hardening.md)

All factors are visible to one lab operator. Meaningful separation requires independent profile custody and control of enrollment. The two names in this demo simulate that arrangement.

## How changes are applied

~~~mermaid
sequenceDiagram
  participant A as Administrator
  participant D as Shared directory
  participant B as Second administrator
  participant O as Operator
  A->>D: Request assignment at current version
  D->>D: Validate and store pending request
  B->>D: Review and confirm request ID
  D->>D: Lock, verify, apply, close affected sessions and audit
  O->>D: Check next protected request
  D-->>O: Deny previous session
~~~

Assignments with a role and changes to an existing role's access require review. A request expires after 15 minutes. The tenant queue holds 100 pending requests. A committed directory edit invalidates outstanding requests across the tenant. Session revocations and rejected requests leave unrelated requests intact. Unassignment, suspension and session revocation take effect immediately. Reactivation preserves prior assignments. Retire or unassign accounts when access must end permanently. An already executing request can finish.

## Configure isolated processes

Use a dedicated private PostgreSQL database and a unique key per tenant. Protect the configuration as a regular 0600 file in an owner-only 0700 directory. Use a dedicated database principal with schema creation rights for initialization and restricted access to the directory table thereafter. Do not give this principal any policy approval privileges. For a local connection supply a JSON object with string fields `user`, `database`, `unix_sock` (absolute private socket path) and `key` (32 random bytes encoded as 64 lowercase hex characters). For TLS replace `unix_sock` with `host`, integer `port`, `ca` (trusted CA file path) and `password`. Keep keys and configuration outside source control.

~~~sh
python -m tools.studio_directory --tenant lab --shared-directory "$CONFIG" init
python -m tools.studio_directory --tenant lab --shared-directory "$CONFIG" enroll --username alice --identity "$ALICE"
python -m tools.studio_directory --tenant lab --shared-directory "$CONFIG" serve --identity "$ALICE"
~~~

Enroll the second administrator separately. Each administrator process accepts one local MFA identity. Usernames are normalized to lowercase for decisions. Protect the identity files and restrict who can create or modify them. Follow the [operator and provisioning guide](studio-directory.md) using `--shared-directory "$CONFIG"` in place of `--directory` on all clients. Pin each operator to its immutable member ID, tenant, workspace, database login and role. OIDC subject and issuer pins still apply. Neither a SCIM account nor group membership supplies an assignment.

Authenticated discovery supports GET on `/scim/v2/ServiceProviderConfig`, `/ResourceTypes` and `/Schemas` under the same SCIM base. Fetch individual resource types by User or Group and schemas by core URN. Lists support startIndex and count with a 100-record cap. The adapter advertises its limited equality filters and PATCH paths. No bulk requests, password changes, sorting or ETags. No external provider has been qualified.

## Maintenance and recovery

Run these examples only against disposable synthetic state. Stop writers and readers first. A session touch can change the checkpoint. Export to a new private file and keep the printed checkpoint separately under independent custody.

~~~sh
python -m tools.studio_directory --tenant lab --shared-directory "$CONFIG" backup --file "$COPY"
python -m tools.studio_directory --tenant lab --shared-directory "$CONFIG" verify
~~~

Enter the independently held current checkpoint at the prompt. To recover after loss, isolate and fence the original writer, verify the latest checkpoint independently and provide a fresh database configuration using the same tenant key. If freshness is uncertain, keep services offline.

~~~sh
python -m tools.studio_directory --tenant lab --shared-directory "$FRESH" recover --file "$COPY"
~~~

Recovery refuses to replace an existing tenant. It clears assignments and pending requests, closes operator sessions and advances the version. Reconcile intervening retirements, review memberships and reapprove assignments before allowing access. Re-enroll or revoke any compromised administrator profiles separately.

The maintenance command `prune --days 30` uses an example cutoff of 30 days. It removes expired sessions beyond the cutoff, eligible retired users without retained sessions and eligible retired teams. It can release retired aliases for reuse. The immutable member ID still distinguishes a new account. The command is destructive and requires an approved retention decision for any real deployment. History, profile files, previous copies, WAL and replicas have separate lifecycles.

## Trust and scale

Each operation loads one authenticated SQLite image from a PostgreSQL row. Writers serialize per tenant. The entire image, including history, is capped at 16 MiB. Plan capacity before this limit because writes can fail, including security changes. Stop access on capacity exhaustion. Clocks, service hosts, key custody and database freshness are trusted. Integrity checks do not encrypt the image. Replay of a previously valid image requires comparison with an independent current checkpoint to detect. This is a bounded implementation for evaluation. It has no automated failover, external immutable audit sink or production erasure guarantee.
