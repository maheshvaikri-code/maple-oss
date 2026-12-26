# Phase 1 build order

Start from 655a67f. Deliver the requested languages and approval guide first. Use ten translated installation guides plus English because no locale list was specified.

- Evidence worker owns tools/check_test_evidence.py and tests/test_engineering_evidence.py. Contract is python tools/check_test_evidence.py durable|applications REPORT.xml.
- Application worker owns tools/check_applications.sh and .github/workflows/applications.yml. Run from root and invoke the evidence contract with applications. Use the existing tools and no new dependency.
- Integration owns durable workflow, regression, guide checks, standards, release notes, and coordination. Verify failures, local synthetic reports, isolated services and full regression. Fresh review follows integration.

For rollback, revert the affected change through review. Block merges while required evidence is unavailable. Keep future identity, API, supply chain, persistence, runtime, recovery, caching, performance, documentation, accessibility and release work separate.
