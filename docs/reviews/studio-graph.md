# Graph Designer review

G4 found that a failed initial read could leave draft controls enabled and retry could discard work. Controls now wait for the pinned document. Independent retest confirmed recovery to v2 and simulation on v1. Lost replies require the matching history in the active editor.

G5 security reviewed scoped permissions, role restrictions and bounded checkpoint metadata. Eight targeted tests passed. Bandit returned zero and npm reported no vulnerabilities. The Python dependency audit was unavailable. No dependency changes.

Independent QA checked composition at node and name limits and suggested verifying Escape and focus return. The final Playwright test exercises both. See [local evidence](../qa/studio-graph.md).
