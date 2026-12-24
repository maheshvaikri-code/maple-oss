# Site qualification work packages

[Brief](../briefs/site-qualification.md) · [ADR](../adr/179-site-qualification.md)

1. S1 tools/site_workflow.py, tests/durable/test_site_workflow.py,
   docs/site-workflow.md. CLI via python -m tools.site_workflow with
   submit, work, replay and verify commands. Use existing Database.from_env,
   DurableClient and DurableWorker, synthetic pure echo workflow in a
   dedicated exercise workspace. Validate expected receipt ID and worker
   marker. Require known test scope and explicit roles. No production
   mutations or new SQL. Report safe JSON. Test real subprocesses.
2. S2 maple/durable/archive.py, tests/durable/test_archive.py,
   docs/audit-archive.md. POSIX private directory, bounded validated
   batches via maple.durable.audit. Atomic no-clobber durable publication,
   idempotent retry, readback under external Anchor, archive eligibility
   requiring verified readback and explicit policy and hold. No deletion
   of evidence, networking or logging of records. Document limitations.
3. S3 tools/site_preflight.py, tests/test_site_preflight.py,
   docs/site-preflight.md. Offline CLI collect and check. Three roles
   observer, primary, standby. Require a unique exercise, same pinned wheel
   and installed version, freshness and distinct host fingerprints.
   Read only local system facts, never output raw machine IDs, names,
   paths, environment or credentials. Provide strict bounded JSON input
   and positive and negative tests on simulated Linux and Darwin.
4. S4 package tests and tools with the distribution, demonstrate locally
   and review independently. Withdraw by retiring the optional tools and
   preserving protected evidence. No changes to existing contracts.
