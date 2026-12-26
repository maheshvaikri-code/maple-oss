# Local candidate · Guardrails and graphs

**Unreleased.** Reviewed runtime snapshot 8412478 on feat/guardrails-graph. The local build retains the checkout's 2.2.0 package metadata. Do not substitute it for a published version or a signed release.

| Scope | Evidence |
|---|---|
| Agent dispatch, resume and approvals | [Phase 2 tests](../../tests/autonomy/test_agent_stages.py) |
| Graph contracts, typed state and routing | [Phase 3 tests](../../tests/autonomy/test_graph_definition.py) |
| Review, amendments, waits, retries and recovery | [Invoice tests](../../tests/autonomy/test_invoice_guardrails.py) and [transition tests](../../tests/autonomy/test_workflow_stages.py) |
| Candidate verification | [Test history and packaging](../qa/local-guardrails.md) |
| Operator guidance | [Guarded execution and limits](../local-guardrails.md) |

The local scope has independent [code](../reviews/local-guardrails-code.md), [security](../reviews/local-guardrails-security.md) and [QA](../qa/local-guardrails-independent.md) reviews. The original agent and workflow entry points remain available. Static distributed admission explicitly rejects local guards. Later distributed work requires its own review.

To roll back, stop admitting protected runs. Preserve the policy, handler versions and checkpoint store until each outstanding operation is reconciled or drained on the original code. Discard pending review grants and require fresh review after restart. Only then restore the prior build for new unguarded work. Never load guarded checkpoints with a legacy worker. No release tag, publication, deployment or production migration is included.
