# Studio agent builder · G5 security review

**Signed off for the disposable offline lab** at `8f4063ab..a84cfb18`. No blocking findings against the builder brief, plan and ADR 274. This assessment covers the feature delta only.

The sensitive data are author fixtures, unsaved drafts and responses. The fleet command boundary also protects approval state and the shared work allowance. Reviewer commands cannot run previews or suites. Every version in the reviewer snapshot replaces builder content with counts and limits. Reports allow only case labels, outcomes, match flags and measurements. Case names remain visible to reviewers by design. Authors should keep private details out of names.

Runtime validation constrains field sets, types, sizes, counts and outcomes. Reference text and refusal terms stay literal. The local tool bindings are fixed. The interface escapes interpolated case text, instructions, reference material, results and traces through Studio's five-character HTML encoder. No new shell, evaluation, filesystem or remote service path was introduced.

The lab holds the lock across the work check and charge. Previews return results only to that request, and each case gets empty history. Staging, submission and promotion require passing evidence for the current version when cases exist. A failed single test clears suite evidence. A rerun revokes an open approval.

## Local evidence

`python -m pytest -q tests/test_studio_builder*.py`

    ============================== 39 passed in 3.71s ==============================

`node tests/studio-agent-builder.mjs` in apps/maple-web

    Builder passed · isolated preview, failed assertion, correction, four-case staging gate, role redaction, themes, zoom and mobile

Pattern scans for private keys and credential prefixes returned zero matches in the changed working files and added lines across outgoing commits. The history scan also checked common literal credential assignments. No manifests or lockfiles changed.

`npm audit --offline` in apps/maple-web

    found 0 vulnerabilities

`python -m pip check`

    No broken requirements found.

The npm result is limited to offline data. Python package consistency was checked locally. The environment lacked pip-audit, so this review makes no current Python advisory claim.
