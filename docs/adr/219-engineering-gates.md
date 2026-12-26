# ADR 219 · Verify execution by surface

Accepted for local development. Keep the existing matrix and security workflows. Add an application job and strengthen the PostgreSQL job. Each uses its own disposable workspace. Use standard-library checks against fresh pytest XML and fixed module identities. Test results come from the same job that runs the tests. They cannot attest to the integrity of arbitrary PR code. Review workflow and control-list changes independently.

Security governance · CISO design review. Allow read-only repository access, no persisted checkout credentials, no secrets, no privileged PR event and only synthetic local application data. Existing infrastructure stays isolated. No security exceptions requested. Hosted enforcement remains a separate repository administrator decision.

The alternative of requiring a single aggregate percentage could miss a removed approval suite. Required suites provide a minimal regression boundary. Line coverage and application-specific thresholds remain separate work.
