# Production qualification checklist

Source candidate 59163a35. Internal host integration only. No version bump, publication, production traffic, credential change or installed service.

| Check | Outcome |
| --- | --- |
| Dialog, Web and task host handoffs | Local integration passed. See the [activation guide](../production-runtime.md). |
| Bounded duplicate delivery, pause, recovery and reconciliation | Passed locally. [Independent QA](../qa/production-qualification-independent.md) repeated the exercise. |
| Locally served Qwen 8B | One approved synthetic answer passed. |
| Scoped KVM worker | One monitored batch passed. The unit has stopped. |
| Aroora and concurrent three-host test | Pending SSH availability and a new KVM monitoring window for simultaneous participation. |
| 24-hour full-rate soak | Deferred by the operator. |
| Customer rollout | Pending independent site acceptance and explicit authorization. |

Review the [evidence](../qa/production-qualification.md) before choosing a target. Record the actual build and dependency pins, identity provider, verified peer domains, secret rotation, budgets, model evaluation thresholds, storage retention, alerts, backup restore and on-call ownership. Require independent release review and contemporaneous metrics in the target environment. Host-side functions need application-specific deployment and session resolution. No browser lab credentials qualify.

To roll back, stop new host submissions and schedules, pause the registered release and reconcile previously accepted work. Quarantine uncertain external effects. Redeploy the prior host code and independently approve the prior matching registered capability. Preserve review stores, persisted receipts and the database admission gate.
