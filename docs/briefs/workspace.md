# Phase 46 · MAPLE Workspace and AG-UI

Teams need a way to see a sourced response, safely edit it and have a different person review the exact version. Developers need a way to use that same interaction from a standard event client.

1. Start a private loopback workspace without a model, network provider or database. Authenticate author and reviewer separately.
2. Run a synthetic support question from a browser and an independent AG-UI client. Display a real MAPLE retrieval result with citation or a clear miss.
3. Edit and submit for review. Reject stale, wrong-role and duplicate decisions. Record at most one synthetic update. Re-read authoritative state after a lost response instead of resending.
4. Exercise failure paths, keyboard navigation, both themes, reduced motion and narrow layouts. Document the supported protocol subset and data lifetime.

Owner approved Phase 46. This private source preview is one slice of the proposed backlog. No production actions, external calls, persistent execution, public SDK changes or new dependencies. Worker loss across server restarts remains a separate Durable exercise.
