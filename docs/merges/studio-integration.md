# MAPLE Studio integration into main · PR 50

Release Manager · 2027-01-01 · Class L · reviewed source `b32fb75f..ca035c2a`. Only these review records and the verdict follow that source.

| Independent member | Decision |
|---|---|
| Code Reviewer | [Pass](../reviews/studio-integration-code.md) |
| Security Reviewer | [Sign-off](../qa/studio-integration-security.md) |
| QA Engineer | [Pass](../qa/studio-integration.md) |
| Project Reviewer | [Sign-off](../reviews/studio-integration-scope.md) |

Unanimous for source merge after hosted checks pass on the final PR tip. No blockers, major findings, vetoes or waivers. No regulated data processing in this synthetic verification. The six stacked branches share one PR. Historical squash merges are accounted for in the scope review. Verify the merged tree against the approved head before synchronizing local main.

No tag, release, production deployment or live qualification. Keep site checks and the deferred soak separate.

## CI follow-up

The same four independent reports extend the unanimous verdict to `ef8dbbd6` and `f4548688`. The Designer walk reproduced 19 nodes instead of 7 after comparison. Both dismissal paths now discard the preview DOM and preserve the draft. The durable job had skipped two opt-in restore tests. Both run with the new job setting and the zero-skip evidence check remains mandatory. No waivers. Hosted checks must pass on the resulting head.

## Studio labels and Designer brand

The same four reviewers approved `89a0095e..2313a932`. The management walk now requires the exact project refresh and empty-state labels. The Designer uses the Studio artwork and primary palette. The design guide records this exception. Eight fresh browser contexts cover the two palettes and four widths. No approval for deployment or site access is implied.
