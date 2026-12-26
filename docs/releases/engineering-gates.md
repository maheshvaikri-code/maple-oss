# Phase 1 · Local candidate

Unreleased. The package version stays unchanged because the work affects CI, tests and documentation. See the [scope verdict](../reviews/engineering-gates-scope.md), [integration history](../qa/engineering-gates.md) and [security review](../qa/engineering-gates-security.md).

- Completed locally. Regression, evidence fixtures, application checks, PostgreSQL rollback and reviewer follow-up.
- Before merging. Review the exact PR head, confirm all four [checks](../engineering-gates.md) on hosted runners and verify repository rules with the administrator. Review pinned action runtime compatibility separately.
- Before publishing. Obtain separate approval, refresh dependency audits and repeat qualification on the release commit.
- Rollback. Restore the last reviewed workflow through a PR and retain the original durable checks. Hold merges while equivalent evidence is unavailable. No schema migration or deployment is involved.
