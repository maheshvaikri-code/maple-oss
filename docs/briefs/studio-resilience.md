# Phase 16 • Identity scale and resilience

1. Add opt-in native relational PostgreSQL storage for Studio identity with parity for approval, session and SCIM operations. Demonstrate operation beyond the 16 MiB serialized format.
2. Exercise automated promotion only in a disposable fenced replication pair. Verify committed identity changes and revocations on the promoted node. Keep physical multi-host and production qualification explicitly separate.
3. Control administrator enrollment, revocation and bounded emergency access. Recheck authorizations on protected requests. Emergency access must never bypass dual control.
4. Rotate authentication keys and retain audit evidence outside the database with independent verification. Test rejection of obsolete credentials and changed evidence.
5. Verify retention and safe recovery against synthetic records. Keep recovery gated on independent evidence. Record site prerequisites and residual limits. No real records, production traffic, external publishing, SDK changes or migration of existing stores.
