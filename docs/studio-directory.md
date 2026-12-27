# Studio identity administration

Phase 14 adds a shared operator directory on one trusted POSIX host. It works with the [Studio sign-in methods](studio-identity.md) and [PostgreSQL approval workflow](management-studio.md). Use a separate directory per tenant. There is no dependency on a cloud account or hosted identity provider.

[Users preview](qa/directory-users.png) · [Security history](qa/directory-history.png) · [Test record](qa/studio-directory.md)

**Qualification scope** — Use disposable synthetic identities only. This implementation retains closed sessions and retired aliases. Real personal data needs approved processing purposes, retention controls and tested erasure across files, history and backups. See the [privacy review](qa/studio-directory-privacy.md).

## Try it with three private profiles

From a configured checkout with Python 3.12, the security and durable extras and PostgreSQL 17 binaries on PATH, run as a non-root user.

~~~sh
python -m tests.studio_lab --directory
~~~

Keep the terminal private. It displays disposable author, reviewer and administrator records. Each contains a URL, username, password and setup key. Use a separate private browser profile per role. Add each key to a test authenticator as a time-based account with six digits, SHA-1 and a 30-second period. Sign in with the current code.

1. In the administrator profile, open **Organizations**. Each organization corresponds to one workspace.
2. In **Users**, create an account. Add it to a team in **Teams**. Observe that membership does not assign access.
3. In **Roles**, create an observer role with read access. Use **Assign access** in **Users** to link an account with a role and its intended database login.
4. Open **Sessions** and revoke the author's session. Refresh the author's workspace to check that sign-in is required again.
5. Suspend and reactivate the reviewer. The original session stays invalid. Review the changes in **Security history**.
6. Press Enter in the terminal to close the lab and discard synthetic data. Remove the test authenticator entries.

The demo puts all factors in one terminal for individual testing. Assign distinct human custodians for independent approval. Never run the lab with real credentials.

## Trust boundary

~~~mermaid
flowchart LR
  A[Administrator with MFA] --> C[Directory console]
  S[Local provisioning client] -->|Scoped HTTPS| P[SCIM Users and Groups]
  P --> D[(Private SQLite directory)]
  C --> D
  O[Operator with MFA] --> B[Studio session]
  B -->|Check current access| D
  B -->|Restricted login| DB[(PostgreSQL policy authority)]
~~~

The directory restricts what a managed Studio process can do. It does not create database users, grant SQL privileges, provision passwords, or change the existing policy approval rules. Author and reviewer access must match the configured database role. Read access allows observation under either existing role. A read-only operator can see the underlying Studio reports. Keep sensitive workloads in separate databases.

Each operator configuration must identify the exact tenant, workspace, role and database login. The protected profile links the authenticated identity to the immutable directory member ID. Verify the intended person's identity independently when making this link. Never match operators by display name. Names are visible to local administrators. Use opaque aliases.

The OS account owning the directory and running the processes is trusted. Direct database or filesystem access is outside these browser controls. Run in a protected service environment. Do not give untrusted users shell access to that account. Existing unmanaged servers remain independent. Stop those listeners before requiring directory enforcement. Do not expose a listener through a proxy or tunnel or place the SQLite database on network storage.

## Provision an administrator

Choose a private directory owned by the service account, with mode 0700. Use a new database file outside the source tree. Keep terminal recording disabled.

~~~sh
mkdir -m 700 "$HOME/.maple-directory"
export DIRECTORY="$HOME/.maple-directory/accounts.db"
python -m tools.studio_directory --tenant northstar --directory "$DIRECTORY" init
python -m tools.studio_directory --tenant northstar --directory "$DIRECTORY" enroll --username custodian --identity "$HOME/.maple-directory/admin.json"
python -m tools.studio_directory --tenant northstar --directory "$DIRECTORY" serve --identity "$HOME/.maple-directory/admin.json"
~~~

Complete the interactive MFA enrollment and wait for the next code. The administrator profile uses the reserved operator admin and workspace Directory. Protect this profile as a credential. A person with write access to the directory is already trusted to administer it. The administrator console has no PostgreSQL connection.

## Bind a managed operator

Create an organization for the exact workspace, then a user and a role. Assign the approved PostgreSQL login and role to that user. Copy the user ID displayed by the console. In the corresponding owner-only Phase 13 identity JSON file, add the top-level string field `member` containing that ID. The profile can use local MFA or an OIDC identity. A directory username is an alias. The MFA username or provider subject is pinned separately in that file. Only use the administrator-approved pairing. Preserve the file's owner-only permissions when editing it. Verify the mapping before launch.

~~~sh
python -m tools.management_studio --tenant northstar --workspace procurement --role author \
  --identity "$HOME/.maple-directory/author.json" --directory "$DIRECTORY"
~~~

A managed file requires the directory argument and vice versa. Development keys cannot enroll managed sessions. Removing an assignment, changing its ceiling, retiring a user or suspending access prevents the old session from authorizing the next protected request. Already dispatched database operations can still complete. Check the policy inbox before retrying them.

## SCIM provisioning

The local adapter implements a subset of the [SCIM 2.0 schemas](https://www.rfc-editor.org/rfc/rfc7643.html) and [protocol](https://www.rfc-editor.org/rfc/rfc7644.html). Start a separate process for each organization. Supply a trusted certificate for 127.0.0.1 and its private key. Use an existing server certificate and a separate test trust store during qualification.

~~~sh
python -m tools.studio_directory --tenant northstar --directory "$DIRECTORY" scim \
  --org "$ORG_ID" --certificate "$CERTIFICATE" --key-file "$PRIVATE_KEY"
~~~

Run the adapter in a private, unrecorded terminal. It refuses redirected standard output. Keep the per-launch bearer private. Send it in the Authorization header only to the exact printed loopback origin. Verify the certificate. Use application/scim+json for request bodies. Stopping the adapter invalidates its bearer. Never put the bearer into URLs, shell history or sample files.

| Request | Supported behavior |
| --- | --- |
| GET /scim/v2/Users or /Groups | List with startIndex and count. Equality lookup on userName or displayName. |
| GET by resource ID | Read a user or team inside the configured organization. |
| POST Users | Core User schema, userName and optional active. No role assignment. |
| POST Groups | Core Group schema, displayName and optional members with value IDs. |
| PATCH Users | PatchOp operations on active. |
| PATCH Groups | Add, replace or remove members. |
| DELETE by ID | Retire a resource and preserve audit history. |

The maximum page size is 100. Use an equality filter such as `userName eq "writer"`, encoded as a query parameter. Empty, repeated and unknown query fields are refused. The current adapter reads the full directory before filtering each page. Monitor memory and storage on larger fixtures. Each team can contain up to 1,000 users.

The subset omits PUT, bulk import, discovery, nested groups, arbitrary schema extensions, role assignment and vendor-specific synchronization. Serialize writes and reread state after conflicts. Test the intended client with disposable identities before considering integration.

## Recovery and retention

The admin view returns the latest 200 security events. The actor column identifies the administration, provisioning or operator channel. It cannot attribute an action to a named administrator. The target is an opaque resource identifier. Use the directory for operational investigation only. It has no externally anchored tamper evidence. An unclean process exit can leave an inert session entry visible until its deadline. Audit identifiers, user aliases, memberships and assignment records are sensitive even without credential material. Protect backups, set a retention schedule and limit the number of people who can read them. Retirement is logical and does not erase personal data.

Stop all writers and operator processes before taking an offline backup. Restore only in an isolated environment. Check tenant, workspace and current authorizations against an independent record, reconcile suspensions made after the backup, review outstanding session records and rotate exposed credentials before restarting. Do not roll back to an unmanaged listener to work around a directory error.
