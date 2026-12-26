# Phase 4 implementation contracts

Frozen base b056bde. All scripts run from repository root on Python 3.12 and return nonzero on failure. See the [brief](../briefs/supply-chain.md).

- Source worker owns tools/check_secrets.py and tests/test_check_secrets.py. Run python tools/check_secrets.py for HEAD or append --base FULL_SHA for all outgoing changes plus HEAD. Accept divergent PR base via revision exclusion. Use Git objects, no checkout of prior commits. Redact paths and values, avoid skipping binary matches. Test synthetic data.
- Inventory worker owns tools/lock_inventory.py and tests/test_lock_inventory.py. Run python tools/lock_inventory.py > inventory.json. Deterministic CycloneDX 1.5 for tools/durable-ci.lock and apps/maple-web/package-lock.json with SHA256 source digests. Check exact pins, duplicates, Web root dependencies vs package.json, registry origins and sha512 integrity syntax. Never echo malformed input.
- Audit worker owns tools/check_web_audit.py and tests/test_web_audit.py. Run python tools/check_web_audit.py from root invoking npm audit in apps/maple-web including development dependencies with scripts disabled. Validate v2 JSON, counts including nonempty dependency coverage, no vulnerabilities at any level, no scanner errors. Bound execution time. Redact all tool output. Use offline fixtures only.
- Integration owns security.yml, workflow tests, operator docs and regression. Run isolated checks before project installation. Retain original checks. No live registry requests in development. Review and qualify the committed integration.

Integration reuses check_secrets.has_secret on archive names and uncompressed members in tools/check_distributions.py with tests/test_distribution_secrets.py. Require one wheel and one source archive in dist before CI, release and publish upload steps. Include existing Vault and credential lifecycle tests in security CI.
