# Guardrails · Phase 1 private contract

This internal module evaluates a proposed action. It has no automatic effect on agents, tools, workflows or approvals. Existing input/output guardrails keep their current behavior. See [local enforcement](local-guardrails.md) to opt in to checks for resumed, delegated and already approved actions.

## Invoice example

Run from the feature checkout. Amounts are integer minor currency units. The reviewer threshold includes the boundary. A blocked payee takes precedence over review.

```python
import json
from time import monotonic
from maple.autonomy._stage_policy import StagePolicy

policy = StagePolicy(json.dumps({
    "schema": 1, "tenant": "acme", "revision": "v1",
    "stages": ["tool.before"],
    "rules": [
        {"id": "review-payment", "stage": "tool.before",
         "target": "payment.execute", "effect": "require_approval",
         "when": {"key": "amount", "op": "gte", "value": 10000}},
        {"id": "blocked-payee", "stage": "tool.before",
         "target": "payment.execute", "effect": "deny",
         "when": {"key": "blocked", "op": "eq", "value": True}}
    ]
}))

def check(amount, blocked):
    return policy.evaluate(
        tenant="acme", revision="v1", stage="tool.before",
        target="payment.execute", facts={"amount": amount, "blocked": blocked},
        deadline=monotonic() + 1,
    ).effect

assert check(9999, False) == "allow"
assert check(10000, False) == "require_approval"
assert check(10000, True) == "deny"
```

## Contract boundaries

- Bind a trusted snapshot to a tenant and revision. The host provides trusted target names and a detached, flat dictionary of at most 128 facts. Do not forward unvalidated user state or permit the actor to choose its own revision.
- A stage must have at least one rule. Omit target to apply to all targets at that stage. Omit when to apply unconditionally. With no matching restriction the evaluator returns allow. This decision alone grants no permission. Supply mandatory baseline permissions separately.
- Equality preserves types. The gt and gte operators compare integers only. Integers must fit the exact JSON range from −9007199254740991 to 9007199254740991. Strings use opaque identifiers of 1–128 ASCII characters beginning with an alphanumeric, followed by alphanumerics, dots, underscores, hyphens or colons. Do not put personal data in identifiers.
- The schema accepts at most 64 KiB, four levels of JSON containers and 128 rules. Duplicate fields and rule IDs are rejected. The policy export contains operands and belongs only in trusted configuration.
- An undeclared stage, scope mismatch, missing referenced fact, invalid fact, expired monotonic deadline or detected clock rollback blocks the operation. The deadline is cooperative. Examine decision.effect explicitly. The decision includes the revision, reason and relevant rule IDs. It carries no input values.
- Only deny and require_approval are rule effects in this slice. Approval requests collect matching rule IDs. No approval is issued or consumed. Exceptions in legacy observer callbacks cannot override a policy decision.

See [design](adr/212-stage-policies.md) and [the full roadmap](plans/guardrails-graph-workflows.md).
