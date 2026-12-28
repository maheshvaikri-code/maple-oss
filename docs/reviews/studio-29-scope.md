# Studio 29 · Local scope acceptance

**PASS for local integration only.** Project Reviewer, 27 December 2026. I compared the [brief](../briefs/studio-29.md), [plan](../plans/studio-29.md) and [ADR 247](../adr/247-studio-29.md) with `539a171..9638172`. Changes after the independently checked revision `1d9276a` in this range affect only the brief and review records. I also read the [local release notes](../releases/studio-29.md) and [retrospective](../retro/2026-12-27-studio-29.md).

| Promise | Evidence supporting acceptance |
| --- | --- |
| Operators can investigate without causing a retry | [Independent QA](../qa/studio-29-independent.md) matched PostgreSQL snapshots, verified denial across scopes, checked exact run, task, generation, agent, node and evaluation evidence, and exercised missing links, uncertainty and approval guidance. |
| Analysts can distinguish unknown values from measured zero | Trends checks cover all four rolling windows, exact filters, retention, partial coverage, absent metrics, recorded zero and large integer precision. |
| Reviewers can verify extension declarations | The ownership walkthrough exposed the approved release and refused the other version. Scoped tests covered absent and conflicting declarations and redaction. |
| Authors can submit immutable workflows for a separate decision | [Security review](../qa/studio-29-security.md) and QA cover altered proposals, stale policy, duplicate submissions, competing decisions, role refusal and terminal failure replay. Only the isolated submissions lab runs fixed offline handlers. Role separation depends on a trusted launcher distributing keys. |
| Status remains understandable in both themes | [Browser evidence](../qa/studio-29.md) and independent QA cover labeled colors, keyboard navigation, unavailable sources, reduced motion, narrow layouts and 200% CSS zoom. The measured contrast minima below apply to run-history labels. |

The [G4 blocker](studio-29.md) on hybrid graphs closed in `45b5e23`. QA verified the parallel editor limit and preservation of longer conditional drafts at `1d9276a`. The shared palette, editor correction and CI walkthrough support the clarified scope. No unrelated runtime, SDK, dependency or deployment changes appeared in the reviewed range. The [guide](../studio-29.md) and [changelog](../../CHANGELOG.md) document the capabilities and limits.

Excerpts from the local QA record, with overlapping suites counted separately.

~~~text
530 passed in 35.16s
light minimum status contrast 5.77
dark minimum status contrast 6.39
Studio 29 passed with scoped incidents, trends, release pins and independent lab review.
~~~

**Signed for local integration only.** I verified that the clean test worktree was at `1d9276a` with no changes and that the subsequent diff through `9638172` contains documentation only. The [final repository regression](../qa/studio-29.md#final-repository-regression) records four conditional broker skips and three missing optional protobuf cases. None concern Studio.

~~~text
6305 passed, 7 skipped, 5 subtests passed in 376.93s (0:06:16)
~~~

The main worktree’s README logo and asset changes fall outside this review. This closes the local entry check without authorizing a merge, publication, deployment or production use.
