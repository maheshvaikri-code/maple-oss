# Sign in to Management Studio

Use one private Studio process per operator. Each process serves one tenant, workspace and database role. Choose the method at launch. Operators cannot switch methods, identities or roles in the browser.

| Method | What the operator needs | Intended use |
| --- | --- | --- |
| Session key | Key from the process terminal | Default development lab |
| Local account | Username, password and current authenticator code | Individually provisioned workstation |
| Single sign-on | Approved provider identity with an MFA assertion | Organization-managed sign-in |

[Local sign-in preview](qa/studio-local-login.png) · [SSO preview](qa/studio-sso-login.png) · [Verification](qa/studio-identity.md)

## Manage accounts centrally

Use the [private Studio directory](studio-directory.md) for a single-host, three-profile lab with an MFA administrator, scoped assignments, operator session revocation and a local SCIM provisioning adapter. The commands below continue to use standalone identities unless explicitly linked to a directory.

## Try the local demo without a session key

From a configured source checkout on a private POSIX workstation, use Python 3.12 with the durable and security extras and PostgreSQL 17 binaries on PATH. Run as a non-root user.

~~~sh
python -m tests.studio_lab --local
~~~

The terminal shows separate author and reviewer records. Open the URL from one record and enter its username and password. In an authenticator, manually add the corresponding setup_key as a time-based account using six digits, SHA-1 and a 30-second interval. Enter the current code in Studio. Use the other record in a separate private profile to complete the [review walkthrough](management-studio.md#walk-through-an-access-change). Press Enter in the terminal to stop the lab. Remove both disposable authenticator entries afterwards. Each run creates new accounts.

The demo deliberately gives one tester both factors and both roles. Keep its terminal private. Use only synthetic data. The original command without --local still generates development session keys.

## Operator prerequisites

Start with the [Studio database setup](management-studio.md). Install the durable and security extras in the checkout environment. Continue to use a trusted local machine, separate OS accounts and private browser profiles. Studio binds to 127.0.0.1 on a random port. Never expose it through a proxy, tunnel or shared web server.

The operator controls the host and its database credentials. Anyone with direct access to those credentials can operate outside the browser. Use independent database accounts and retain PostgreSQL approval checks. Enforce distinct people in the identity directory and grant process. Studio cannot establish that two separately provisioned identities belong to different people.

## Provision a local account

Only deploy the account file on a POSIX host. Use a private directory outside the checkout, such as an existing $HOME/.config/maple owned by the operator. Protect it with owner-only permissions. In the operator's environment, set MAPLE_PG_USER to the intended database login. Run the enrollment command in a private interactive terminal. Keep terminal recording disabled. Use an opaque account alias because command history and process listings can include --username. The tenant, workspace and role are visible on the local sign-in page before authentication. Keep names free of sensitive information.

~~~sh
python -m tools.management_studio --tenant northstar --workspace procurement --role author \
  --enroll-local "$HOME/.config/maple/author.json" --username alex
~~~

Use a unique password of 12 to 256 printable characters stored in a password manager. The server stores a salted scrypt verifier. The identity file must be owned by the process user, have no group or other permission bits, and have no symbolic or hard links. Enter the displayed setup key in a separate authenticator using six digits, SHA-1 and a 30-second period. Verify the current code. Wait for a fresh code before signing in. Treat the setup key as a credential. It is stored alongside the password verifier in the protected configuration file. Restrict backup access accordingly.

~~~sh
python -m tools.management_studio --tenant northstar --workspace procurement --role author \
  --identity "$HOME/.config/maple/author.json"
~~~

Open the printed loopback address. Enter the username, password and current code. The process accepts five login attempts per rolling minute. After a refusal for rate limiting, wait a minute and check system time before retrying. Codes are single use within the running process. Do not restart a server to bypass throttling. Use a single process per enrollment. Restarting clears its in-memory replay history and attempt counters.

## Configure single sign-on

Obtain approval for identity processing by the chosen provider before real use. Register a public native OIDC client for authorization code flow with PKCE S256. The provider must permit [loopback redirects with a dynamic port](https://www.rfc-editor.org/rfc/rfc8252.html#section-7.3) on the exact path /auth/callback at 127.0.0.1. Require the provider to enforce MFA and return the [mfa authentication method](https://www.rfc-editor.org/rfc/rfc8176.html) in the signed ID token. Verify the provider's own session lifetime, account recovery and offboarding policies before use.

Provide a protected JSON file with exactly these fields. Use a trusted administrative source for issuer metadata and signing keys. Never use a key supplied by the browser. Pin the immutable provider subject for this operator. Do not substitute a display name or email address.

| Field | Value |
| --- | --- |
| mode | oidc |
| tenant, workspace, role | Exact launch arguments |
| operator | Exact PostgreSQL operator login |
| settings.issuer | Exact trusted issuer identifier |
| settings.authorization_endpoint, settings.token_endpoint | Configured HTTPS endpoints |
| settings.client_id | Registered public client identifier |
| settings.subject | Exact provider subject |
| settings.public_key | Pinned RSA public key in PEM format, including line breaks |
| settings.kid | Corresponding key identifier |

Use HTTPS endpoints without embedded credentials, query parameters or fragments. Studio uses RS256 and requires a pinned RSA key of at least 2048 bits. A pending sign-in expires in five minutes. Only a random tab binding goes into session storage. It is removed on callback. If sign-in is abandoned, close the tab to remove the binding. No provider refresh token is retained.

Use the same launch command with --identity pointing at the OIDC file. Select **Continue with single sign-on**. The browser returns to Studio after provider authentication. Approval privileges come from the pinned database operator and server role. Provider groups do not grant Studio permissions.

~~~mermaid
sequenceDiagram
    actor B as Operator browser
    participant S as Studio on loopback
    participant P as Pinned provider
    participant D as PostgreSQL
    B->>S: Start with per-tab binding
    S-->>B: Authorization URL with state, nonce and PKCE challenge
    B->>P: Sign in with MFA
    P-->>B: Return code and state to loopback
    B->>S: Finish with binding, code and state
    S->>P: Redeem code with original verifier
    P-->>S: Signed ID token
    S->>S: Check identity, signature, timing, audience, nonce and MFA
    S-->>B: Short-lived opaque Studio credential
    B->>S: Request a permitted action
    S->>D: Use bound operator and existing controls
~~~

## End a session or revoke access

Enterprise sessions expire after 15 minutes of inactivity or eight hours total. Background snapshot reads do not reset the idle timer. Signing in again replaces the previous Studio session. Save work before signing out. Unsubmitted drafts are held only in memory.

Use **End session** to revoke the local session. Close the profile and sign out of the provider separately on shared devices. A provider session may permit a subsequent sign-in. Provider account changes do not continuously revalidate an existing Studio session.

For immediate revocation, stop the affected process, restrict the database account, revoke the provider identity or retire the local enrollment and reconcile any in-flight decisions. Restart only after verifying the new binding. For local password or authenticator replacement, provision a fresh file under a new name. For signing-key rotation, verify the replacement pin through a trusted channel and restart with the updated file. There is no password reset endpoint or automatic signing-key discovery.

When retiring credentials, remove retired identity files under your approved retention procedure and expire copies in backups and terminal archives. A stopped process invalidates its active sessions. Keep revoked identities disabled during any recovery.
