# MAPLE Time Travel · Phases 58–65

Starting at c10b2f7c, let an investigator inspect a recorded run at a chosen boundary, branch safely, and compare the result with the original. Preserve Studio colors and all existing clients. Exercise synthetic input and offline model fixtures only. External tools, order placement, live model calls, hosted CI, public distribution, production writes, remote hosts and long soak are excluded.

| Phase | Acceptance |
|---|---|
| 58 | Index immutable checkpoints from actual completed durable stages. Read a selected historical state across process restarts. |
| 59 | Replay recorded tool and model outputs with no handler invocation. Fail closed on missing or inconsistent evidence. |
| 60 | Fork from a selected checkpoint. Bind parent identity, exact revision, retained prefix and request ID. Preserve the parent across retries and races. |
| 61 | Change eligible inputs, selection agent or offline model and execute the remaining synthetic steps. Reject incompatible changes. |
| 62 | No external effects or inherited decisions. Reject unauthorized input, cross-tenant reads and conflicting replay. |
| 63 | Compare decisions, evaluation, token usage and test cost with MAPLE Observe. Separate reused evidence from new work. |
| 64 | Inspect a timeline and differences through the approved local surface. Verify failure and recovery behavior. |
| 65 | Exercise multiple independent worker processes on a private PostgreSQL instance, restart, races, bounded storage and rollback. Report actual limits. |
