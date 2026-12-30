# Workspace operations plan

Audit by capability against owner code, test evidence and remaining integration gaps. Map all top-level Python packages and user applications. Treat prior reports as historical. Verify the new paths directly.

Independent packages share only the existing lab and frozen private contracts below.

- Qualification uses tests.workspace_runtime_lab.cluster and launch. Add python -m tests.workspace_scale_lab --replicas N for one to three processes per stage, with two gateways, unchanged launch record format and Enter to close. python -m tests.workspace_scale_trial compares one and two replicas using the same synthetic inputs. No model or external host. Check compatible provider-neutral installation inputs without changing the deployment target.
- Evaluation uses tools._workspace_quality.assess(question, source, draft) returning a dict with verdict (pass, fail, abstain or unknown) and checks (list of fixed short labels). No user strings returned. A separate python -m tools.workspace_quality compares matched baseline and simulated model fixtures. No live model. This advisory heuristic cannot authorize a decision.
- Routing, recall, workflow inspection and recovery integrate into existing authenticated paths subject to the approved boundary. Keep standalone offline checks usable without new privileges. Test isolation, restart, unavailable data, conflicts and negative paths.
- Run focused tests and the full available local suite, independent reviews, docs, and a retrospective. Record unexecuted environments explicitly.
