# Phase 42 · Independently verified build evidence

1. Bind the existing enterprise manifest, locked dependency inventory and exact built distributions to a specific version, revision and run. Recheck package contents against the trusted checkout without extraction or installation.
2. Verify a detached signature using a separately supplied trusted public key and independently recomputed evidence. Reject altered inputs, substituted keys, wrong contexts, malformed receipts and missing evidence.
3. Rehearse signing with a disposable in-memory test key and verify in a separate process. Run on the hosted build before artifact upload. Suppress keys, source text and input details in logs.
4. Document evidence coverage and gaps. Never imply regulatory certification, verified builder identity or release authority. No production keys, credential provisioning, customer data, public API, release or publication changes.
