# Studio identity scale and recovery

Phase 16 adds a native PostgreSQL directory to [shared Studio](studio-hardening.md). Use synthetic identities on isolated systems. The earlier file and serialized directory modes remain available. Native mode requires a fresh database per tenant. There is no in-place conversion.

## Run the five-profile lab

Use Python 3.12, the existing durable and security dependencies and PostgreSQL 17 tools on PATH. Run from the source checkout as an unprivileged POSIX user in a private terminal.

~~~sh
python -m tests.studio_lab --native
~~~

The lab prints private URLs and disposable credentials. Open a separate browser profile for each role. For password profiles, enter the setup key into a test authenticator using six digits, SHA-1 and a 30-second interval. Keep the terminal unrecorded. Press Enter to stop the lab, then remove the authenticator entries.

| Profile | Try this |
| --- | --- |
| administrator | Add a synthetic account in Users and request a role assignment. |
| approver | Inspect the proposed database login and confirm or reject the request in Approvals. |
| author | Open the workspace, then refresh after the responder revokes your session. |
| reviewer | Use single sign-on through the disposable HTTPS issuer. The automated Chrome test pins its certificate. An ordinary browser may reject it. Keep verification enabled. |
| responder | Suspend the author or remove access, then inspect Security history. This profile expires 15 minutes after registration. |

[Desktop emergency view](qa/studio-emergency.png) · [Mobile emergency view](qa/studio-emergency-mobile.png) · [Verification record](qa/studio-resilience.md)

## Service boundaries

~~~mermaid
flowchart LR
  MFA[Named MFA administrator] --> Admin[Studio administration]
  Responder[Temporary responder] --> Admin
  Operator[Managed operator] --> Studio[Studio session checks]
  SCIM[Scoped SCIM client] --> Adapter[Local TLS provisioner]
  Admin --> Directory[(Native identity database)]
  Studio --> Directory
  Adapter --> Directory
  Studio --> Policy[(Separate policy database)]
  Directory -->|Ordered audit export| Archive[Private archive]
  Archive -->|Detached witness| Custodian[Independent custodian]
~~~

Native mode stores rows in the maple_identity schema. A transaction takes a shared or exclusive lock on the tenant state record and verifies the active key identifier. Bound administrators also check their enrollment, revocation and expiry against database time. Edits, session invalidation and audit inserts commit together. Session checks query indexed records. This removes the serialized image cap. Writes still serialize per tenant. Large lists and long audit exports can delay other work. Audit exports hold a shared lock and fetch 512 records per batch. Schedule them while changes are paused.

Use a dedicated database and private configuration in the [shared directory format](studio-hardening.md#configure-isolated-processes). The initializer needs schema creation privileges. Restrict ongoing table and sequence access to trusted service identities. Restrict enrollment, maintenance, shell access and configuration files to independent custodians. The administrator registry controls the application boundary. Anyone with unrestricted database, key or host control is outside this trust boundary.

Use the following examples only in an isolated test environment. Set CONFIG to a private configuration path and choose new profile paths in a private directory.

~~~sh
directory() {
  python -m tools.studio_directory --tenant lab --native-directory "$CONFIG" "$@"
}
directory init
directory enroll --username alice --identity "$ALICE"
directory enroll --username bob --identity "$BOB"
directory serve --identity "$ALICE"
~~~

Start Bob in another terminal using his profile. Each enrollment creates a protected local profile and registers its credential fingerprint. Usernames and authenticator fingerprints remain reserved after revocation. Use a new name and new factors for replacement. If registration fails after file creation, the local file alone grants no access. Verify registration before using a new profile.

Use the same native configuration flag on the [managed operator and SCIM commands](studio-directory.md). Keep operator database logins distinct from the directory service account. Provisioning creates no assignment. The operator needs both directory authorization and the appropriate PostgreSQL policy privileges.

## Contain an incident

~~~sh
directory enroll --username responder --identity "$RESPONDER" --emergency-minutes 15
directory serve --identity "$RESPONDER"
~~~

Emergency duration is 1–30 minutes from registration. The responder can inspect the directory, suspend users, remove assignments and revoke sessions. They cannot restore access, approve requests or change roles. Removing the emergency flag creates a regular administrator, so review the exact command before enrollment. To revoke the profile early, run the following in the maintenance terminal.

~~~sh
directory revoke-admin --username responder
~~~

Revocation cancels outstanding proposals and blocks the next protected operation. An in-flight operation can finish. Retiring an operator remains separate from revoking an administrator.

## Archive and rotate

Quiesce writers, stop operator processes while they can still close sessions, then stop administration and provisioning. Use a new private archive path. The printed witness authenticates the exact ordered NDJSON bytes including tenant and format. Keep it under independent custody. Supply the witness at the prompts.

~~~sh
directory archive --file "$ARCHIVE"
directory verify-archive --file "$ARCHIVE"
directory verify-history
directory rotate --new-config "$NEXT_CONFIG"
~~~

The new configuration must connect to the same database with a fresh 32-byte application key. Keep all other settings unchanged. After committing rotation, use NEXT_CONFIG for all services. Check the new generation before reopening. Never revert to retired keys. If the commit outcome is uncertain, keep clients stopped and verify the active generation and audit record before another attempt.

Rotation preserves grants and proposals. It does not rotate the PostgreSQL service password. Keep the export-time configuration protected for offline archive verification. Audit copies are authenticated plaintext. The HMAC depends on the confidentiality of the key and independent custody of the witness. It does not prevent a trusted database administrator from rewriting history before export.

## Failover and recovery

~~~sh
python -m tools.studio_resilience_drill
~~~

The standalone drill creates its own private PostgreSQL 17 pair. It takes no site credentials. The controller is authorized for one attempt. It stops the original writer and quarantines its control file. It checks the replay position, workflow receipt and revoked session before promoting the standby. After promotion it verifies the timeline and audit history and refuses a second attempt. It then checks a stopped physical copy against a separate manifest and starts a fresh destination. This is a disposable lab procedure. Never move a production control file using this drill.

~~~mermaid
sequenceDiagram
  participant C as Lab controller
  participant P as Writer
  participant S as Standby
  participant R as Isolated restore
  P->>S: Synchronously replicate committed revocation
  C->>P: Check receipt and WAL, then fence
  C->>S: Verify replay, receipt and revoked session
  C->>S: Promote once and verify ancestry
  S->>R: Stop and copy verified files
  C->>R: Compare history with independent witness
  R->>R: Revoke administrators and clear runtime access
~~~

For an isolated restored copy, first verify the full backup and its provenance separately, including WAL and tenant identity. Stop all clients and fence the source. Reconcile later retirements and revocations. A witness checks audit history only. It cannot authenticate every restored table or establish freshness by itself. If the latest witness or the source fence is uncertain, do not proceed.

After independent authorization for the destructive reset, point CONFIG at the isolated restored copy and run the following commands. Never run the reset against a live database.

~~~sh
directory verify-history
directory reset-recovery --isolated-restored-copy
~~~

The reset verifies the witness again under the write lock. It revokes administrator bindings, clears pending requests and operator assignments, closes sessions and records a new event. Use new profiles, rotate the application key, review membership and reapprove required assignments before reopening.

The maintenance command `directory prune --days 30` illustrates a cutoff for eligible retired users, teams and expired sessions. This is a logical deletion. It does not erase retained administrator reservations, audit records, old files, replicas, WAL or backups. Real records require separate processing, retention and erasure approval and tested controls over every copy.

[Remote client trial](qa/studio-resilience-site.md) · [Rollback and remaining site gates](releases/studio-resilience.md)
