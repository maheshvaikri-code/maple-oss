# 207 · Business metadata reads

Reuse the Phase 3 bounded HTTPS profile and Phase 4 operator model. A generic URL proxy permits excessive scope. Vendor SDKs could automate credentials but would introduce dependency and deployment costs. Fixed GET routes can share existing alias validation, approval and error handling while keeping each projection independent.

Operator configuration → one scoped Gateway → grant and approval → alias mapping → one GET → resource identity and scalar validation → caller. Denial or invalid input stops before dispatch. Provider errors fail the individual call. ADR 202 audit and local expiry apply. No new persistent data. Trust the host for DNS, TLS, token scope, logs and access decisions. Process responses in memory only. Use synthetic records only. Keep names, notes, balances, payment instruments and customer identifiers out of results. Reassess before any live use or expansion to writes.

Limit each operation to 256 aliases, each response to 1 MiB and transport timeout to 10 seconds per socket operation. No automatic retry. Roll back by withdrawing the configured operation and retiring the isolated install.
