# Studio identity privacy review

**G5 • Compliance Officer • Pass for synthetic local verification only.** Reviewed
`8b31e32..1b5499e` against the Phase 13 brief and local operator guide.
No real provider, personal records or production deployment were authorized.

## Data and controls

- Studio binds the PostgreSQL login, role, tenant and workspace to one
  operator. The loopback sign-in screen discloses scope and role before
  authentication. Use nonpersonal labels on a trusted host.
- Local enrollment stores a username, salt, scrypt verifier and authenticator
  secret with that binding. The operator owns the private file. Password and
  code are transient. Enrollment displays the setup secret on the terminal.
  The username argument can enter shell history and process listings.
  Use an opaque alias and keep terminal recording off.
- The OIDC file stores the subject, issuer, endpoints, client ID and signing
  key metadata. The browser requests only openid with client ID, redirect,
  state, nonce and PKCE challenge. Studio sends the code, verifier, client ID
  and redirect to the configured token endpoint. Studio checks signed claims
  including subject and MFA in memory. Neither flow adds a database account
  store or a new analytics destination.
- HTTP access logging is suppressed. Authentication failures are generic.
  Responses use no-store and no-referrer. The callback script replaces the
  URL and removes the random tab binding. An abandoned flow can leave that
  binding in session storage until replacement or tab closure. Server state
  becomes unusable after five minutes and is purged on consumption, a new
  start or process exit. The pending map holds at most 32 entries.
- Studio keeps one bearer in memory. Rotation and logout revoke it.
  Checks reject it after 15 minutes idle or eight hours total. Expiry is
  checked on use. Stop the process to discard loaded credentials.

## Before real use

The deployment owner must record the basis for authenticating real operators,
approve any provider, its processing locations and retention terms, and set
a retirement schedule for identity files, authenticator copies and backups.
Replacing a file does not remove older copies. No automated file or backup
expiry was demonstrated. Provider logout and database audit retention remain
separate responsibilities. No legal determination or production clearance.

The durable CI pin reuses PyJWT 2.15.1. Its installed MIT license permits use
under the repository dependency policy for this Apache-2.0 project. Preserve
the notice if redistributing copies.

## Local evidence

Ran the three identity suites with pytest defaults overridden to avoid
coverage and cache writes. Pytest also warned about the unset asyncio fixture
loop scope.

~~~text
$ python -m pytest -o addopts='' -p no:cacheprovider -q tests/test_studio_{auth,identity,oidc}.py
.........................................................                [100%]
57 passed in 3.47s
~~~

A separate temporary-directory check loaded a synthetic owner-only local
file, let the directory close, verified absence and required FileNotFoundError
on reload. This exercises removal on the local filesystem only.

~~~text
Retired synthetic file absent, reload refused
~~~
