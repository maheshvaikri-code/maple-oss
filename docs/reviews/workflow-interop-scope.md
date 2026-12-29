# Phase 41 · Project review

**Project Reviewer signs G6 entry for Phase 41.** Reviewed `d9fd1d30..f6eefd2f` against the [brief](../briefs/workflow-interop.md), [plan](../plans/workflow-interop.md) and [ADR 253](../adr/253-workflow-interop.md).

1. **Conversion.** The converter constructs two unbound definitions from bounded topology data. It sorts each parallel group and rejects any mismatch between a node’s dependencies and the preceding group. The [independent QA report](../qa/workflow-interop-independent.md) records the four-node sweep, size boundaries and identical failure diagnostics. The [security review](../qa/workflow-interop-security.md) confirms the separation between conversion and synthetic execution.
2. **Runtime comparison.** The [verification record](../qa/workflow-interop.md) covers six fixed workflows, including repeated groups and both size limits. Core checks commit counts and completed nodes. Web checks dependency results, grouped events, step counts and terminal output. Both exercise a blocked join after branch failure. The [code review](workflow-interop.md) records focused regression and drift checks.
3. **Operator guidance and compatibility.** The [guide](../workflow-interop.md) covers the format, refusals, limits, binding responsibility and reproduction. The only change since the independent reviews was the hosted check reference in `f6eefd2f`, resolving the documentation finding. I traced Application checks through `tools/check_applications.sh` to the standalone parity test. Both READMEs, the enterprise matrix and the unreleased changelog describe this scope.

No scope deviations or open major findings. The diff leaves SDK sources, dependency manifests and the linear checker unchanged. No claim extends to stateful workflows, vendor imports or deployment. Protected merge still requires the recorded council verdict and successful hosted checks.

I checked the recorded format, lint, type and regression results against the local logs. The [QA record](../qa/workflow-interop.md#local-checks) explains the environment-dependent skips, alternate coverage and transport exclusions. Full local run summary follows.

~~~text
6680 passed, 7 skipped, 5 subtests passed in 384.58s (0:06:24)
~~~
