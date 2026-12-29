# Phase 44 · Studio transition to main

Release Manager · 29 December 2026 · c4bc021b..faaff7c5 · only review records follow. The owner authorized integration after green hosted checks.

| Member | Decision |
| --- | --- |
| Code Reviewer | [Passed](../reviews/studio-transition.md) |
| Security Reviewer | [Passed locally subject to hosted audits](../qa/studio-transition-security.md) |
| QA Engineer | [Passed](../qa/studio-transition-independent.md) |
| Project Reviewer | [Scope approved](../reviews/studio-transition-scope.md) |

Unanimous conditional approval, no findings or vetoes. [Local evidence](../qa/studio-transition.md) records the initial failures and final checks. Require all hosted gates on the final head, verify refs and compare the resulting tree. Synthetic fixtures only. No deployment or release. Revert the transition, CSS and matching regression tests together if needed.
