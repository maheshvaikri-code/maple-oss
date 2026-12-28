# Integrated Studio and qualification source · PR 35

Release Manager · Enterprise · Class L. The owner requested ongoing push and merge. Scope includes the [Studio verdict](studio-35.md) and [local qualification verdict](enterprise-30-45.md). No release, external provider, production write or persistent execution.

The Windows run on 5e01f5f failed because a Studio test assumed a POSIX ledger. The owner previously approved verifying refusal without side effects on Windows while retaining POSIX coverage. d0cf349 implements that correction. The unpublished qualification changes were replayed onto that base before push. The implementation reviewed locally as b2662f4 corresponds to dd05b18 and the reviewed documentation at c0db27f corresponds to b22fe74. The only additional files in the comparison are the Studio verdict records and the corrected test.

| Role | Independent integration check |
| --- | --- |
| Code | [Review](../reviews/enterprise-integration.md) |
| Security | [Review](../qa/enterprise-integration-security.md) |
| QA | [Review](../qa/enterprise-integration.md) |
| Project | [Review](../reviews/enterprise-integration-scope.md) |

Require final hosted CI including native Windows, packaging, full local tests and exact branch and base checks before squash. Preserve local edits. Compare the merged tree to the checked head. Roll back with a reviewed revert. Synthetic fixtures only.

Unanimous approval for source integration subject to those checks. No outstanding blocker, major finding, waiver or veto.
