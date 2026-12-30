# Workspace operations plan

Audit by capability against owner code, test evidence and remaining integration gaps. Map all top-level Python packages and user applications. Treat prior reports as historical. Verify the new paths directly.

Independent packages share only the existing lab and frozen private contracts below.

- Qualification uses tests.workspace_runtime_lab.cluster and launch. Add python -m tests.workspace_scale_lab --replicas N for one to three processes per stage, with two gateways, unchanged launch record format and Enter to close. python -m tests.workspace_scale_trial compares one and two replicas using the same synthetic inputs. No model or external host. Check compatible provider-neutral installation inputs without changing the deployment target.
- Evaluation uses tools._workspace_quality.assess(question, source, draft) returning a dict with verdict (pass, fail, abstain or unknown) and checks (list of fixed short labels). No user strings returned. A separate python -m tools.workspace_quality compares matched baseline and simulated model fixtures. No live model. This advisory heuristic cannot authorize a decision.
- Routing, recall, workflow inspection and recovery integrate into existing authenticated paths subject to the approved boundary. Keep standalone offline checks usable without new privileges. Test isolation, restart, unavailable data, conflicts and negative paths.
- Run focused tests and the full available local suite, independent reviews, docs, and a retrospective. Record unexecuted environments explicitly.

## Approved boundary

The user authorized audited closure only in the synthetic lab without model retry. Phases 52–55 are local tools and reports only. No browser, SDK, HTTP, gateway or worker behavior changes for those phases.

- python -m tools.workspace_routes runs a local synthetic session over existing handbook functions. Support durable scoped context in a private local file with explicit tenant and thread, fresh mode and deterministic specialist selection. Never import live conversations. Route only to fixed offline operations. Output a bounded trace and answer for the local caller. No shared schema with the gateway.
- python -m tools.workspace_operations inspects real local Workspace runs and stage history. Gate any closure with an independent operator credential, exact tenant/run and revision checks. Do not issue a durable resolve or retry. Preserve the original incident and mark the Workspace run ID as closed. Deny closure outside the disposable lab.
