# Phase 4 · Secrets and dependency integrity

From b056bde. Close the [assessment](../reviews/engineering-controls-2026-12-26.md) gaps for local source controls and proposed hosted security checks. A maintainer must be able to scan Git content without disclosing credentials, identify exact locked components, detect Web dependency findings and distinguish unavailable checks from successful checks.

1. Fail closed on known credential formats in the tracked candidate and outgoing commit range. Include removed-in-range secrets. Report safe metadata only. Cover synthetic fixtures, Git failures and clean input.
2. Validate Python qualification pins and Web lock integrity metadata offline. Emit deterministic CycloneDX JSON for both lockfiles, with source digests and exact components. Reject malformed, missing or ambiguous input.
3. Wire these checks and a Web npm audit into read-only security CI alongside the existing Python controls. Fail on missing or malformed evidence, findings or scanner errors. Exercise local command and workflow fixtures. Document coverage, rotation, rollback and release limits.
4. No new dependencies, public API changes, external actions, real credentials or deployment. Preserve existing checks. Qualify locally and independently review.
