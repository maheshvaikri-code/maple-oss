# Enterprise identity for RunServer

Use this optional listener for one tenant with dedicated registries and stores. The existing local RunServer, RunClient and generic AuthenticationManager are unchanged. This is a resource server for certificate-bound OAuth access tokens. An external authorization server issues tokens. Provisioning, interactive sign-in, MFA, human directory enrollment and the reviewer UI remain host responsibilities.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as EnterpriseRunServer
    participant H as Host directory and audit
    participant R as Review store
    C->>S: Mutual TLS and access token
    S->>S: Verify issuer, signature, claims and client certificate binding
    S->>H: Active token, exact route permission and assignment
    S->>S: Read bounded request and bind actor
    S->>H: Recheck authority and record admission
    alt Independent reviewer and audit accepted
        S->>R: Decide or respond
        R-->>C: Operation result via server
    else Denied
        S-->>C: Refuse without changing review state
    end
```

## Provision an isolated host

Install `python -m pip install -e '.[security]'` from this checkout. Supply the issuer's pinned RSA public keys as cryptography RSAPublicKey objects of at least 2048 bits. Use a dedicated client CA bundle and a server certificate with a matching private key and loopback IP subject alternative name. Never pass private material in request bodies. Keep the unencrypted server key in restricted host storage.

```python
from maple.autonomy.enterprise import EnterpriseRunServer
from maple.security.access_policy import AccessPolicy
from maple.security.access_token import AccessTokens


def build_server(registry, stores, directory, journal, pins, files):
    tokens = AccessTokens(
        issuer="https://issuer.example", audience="maple", tenant="one",
        keys=pins, active=directory.token_active,
    )
    policy = AccessPolicy(
        allowed=directory.permits, review=directory.assignment,
        audit=journal.record_admission,
    )
    return EnterpriseRunServer(
        registry, tokens=tokens, policy=policy,
        server_cert=files.cert, server_key=files.key, client_ca=files.ca,
        approval_store=stores.approvals, human_input_store=stores.inputs,
    )
```

This wiring example expects host objects. See the [executable loopback fixture](../tests/autonomy/test_enterprise_server.py) for a complete synthetic setup. Use an HTTPS client configured to verify the server certificate, present the enrolled client certificate and key, and send one Authorization header with a Bearer token. Legacy RunClient has no client certificate option.

## Host contract

- `token_active(tenant, token_id)` must confirm an active grant with exactly True. Include client status and certificate revocation in the host's grant lifecycle. No remote key discovery or automatic CRL retrieval is performed.
- `permits(permission)` must return exactly True for the tenant, subject, client ID, HTTP method, decoded path tuple and route scope. Default deny. Give reviewers access only to the exact records they need. A list endpoint grants visibility into the entire result. Treat routing, restore and generic invocation privileges as authority over all targets reachable through that route. If finer checks depend on the body, deny that endpoint or enforce them in the host handler.
- `assignment(permission)` must return a [Review](../maple/security/access_policy.py) from the authoritative record for the tenant and request. Missing ownership denies the decision. Map all accounts for the same person to one canonical subject. The assigned reviewer must differ from both the submitter and executor. Make IDs immutable and never reuse request IDs. The host must also prevent the reviewer from assuming an executor role later.
- `record_admission(permission)` must durably acknowledge with exactly True. Store restricted, opaque identifiers. The permission contains the operation and route, without credentials or request bodies. This records admission, not the decision outcome. Reconcile with the approval or interaction store for outcomes. Apply host retention and access policy to both records.
- Callbacks run synchronously on request threads. Use thread-safe providers with bounded timeouts. Permission and ownership queries must be safe to repeat. Authorization is evaluated at admission. Directory changes do not cancel in-flight work. For transactional grant checks during consumption use [distributed guardrails](distributed-guardrails.md).

## Token profile and operations

Use the [OAuth JWT access token profile](https://www.rfc-editor.org/rfc/rfc9068) with exactly alg RS256, typ at+jwt and a pinned kid. Require exact iss, single aud, tenant, sub, client_id, jti, integer iat and exp, optional integer nbf, and a space-separated scope string of unique explicit grants. Maximum lifetime is 900 seconds. Synchronize clocks. Require [certificate confirmation](https://www.rfc-editor.org/rfc/rfc8705#section-3) in cnf using x5t#S256 for the client leaf. Use opaque ASCII identifiers and avoid personal information in claim values.

Rotate issuer public keys with `tokens.replace_keys(mapping)`. Add new pins before issuing new tokens, then retire previous pins. Removal invalidates tokens signed under retired key IDs at verification. Rebuild the listener to change the TLS key or trust roots. On an outage stop accepting requests, restore a previously qualified identity configuration and verify denials before resuming. Never fall back to an anonymous listener.

This profile stays on loopback. It supplies no public ingress protection or organization-wide SSO. Designer, Connect, Web and PostgreSQL retain their own access boundaries. See [ADR 220](adr/220-enterprise-identity.md).

## Request behavior and checks

The HTTP bearer boundary accepts at most 4096 UTF-8 bytes. POST requires an application/json object with one length header. Use only `{"approved": true}` or `{"approved": false}` at an approval decision. Submit a new request to change arguments. For human responses omit actor_id or supply the authenticated subject. An unauthenticated TLS peer never reaches HTTP. Invalid bearer credentials return 401. Policy or audit denial returns 403. Invalid JSON returns 400.

Run the identity step of [CI](../.github/workflows/ci.yml) with the security extra and pytest installed. It requires both the token and policy suites and named end-to-end cases in the [Phase 1 checker](engineering-gates.md). No external identity provider is contacted.

The ten-second socket timeout bounds inactivity. There is no listener-wide worker limit. Some unknown paths within broad scope families can reach the admission callbacks before dispatch rejects them. Always use an exact method and path allowlist and treat admission records as attempts. Keep this listener private.
