# Phase 16 • Local release checklist

Checkout-only tools on feat/studio-resilience. Runtime 97fe36a. No SDK change, published version, tag, production migration or service deployment. [Operator instructions](../studio-resilience.md), [verification](../qa/studio-resilience.md) and [scope review](../reviews/studio-resilience-scope.md) accompany the Unreleased changelog.

## Preflight and withdrawal

Initialize a separate empty database for one tenant. Control enrollment and maintenance separately from Studio operators. Check revocation, emergency expiry, key generation and archival custody before any rehearsal. Keep all databases and profiles synthetic.

To withdraw, stop operator processes first, then administrators and provisioners. Isolate the database, close service privileges independently and retain evidence. Determine committed state before any retry. Do not restore a retired key or downgrade a live directory to file mode. Use e90ffb1 for separate Phase 15 development only. A restored copy requires fresh access decisions after the verified reset procedure.

## Site gates

The monitored KVM exercised one synthetic load client. Aroora was unreachable. Production failover requires independently demonstrated fencing, verified replication and an approved promotion decision. Separate custody of keys, administrator profiles, backup manifests and current audit witnesses must be tested at the actual site. Real-data processing, erasure over every copy, provider acceptance, accessibility testing, hosted CI and publication decisions remain open. The 24-hour soak is still deferred.
