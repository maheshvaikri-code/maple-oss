# Guarded recovery review

G4 identified a blocker in the added inventory query. PostgreSQL encoded an absent checkpoint and JSON null identically in a composite. A regression reproduced equal digests. Recording the SQL null flag separately fixed it. Independent verification of the inventory, worker-loss and restore checks reported

```text
1 failed, 10 passed in 4.80s
11 passed in 4.70s
```

G5 QA confirmed recovery and refusal to replay uncertain effects. Security review found no outstanding scoped findings. Dependency audit evidence was verified separately. See [qualification](../qa/graph-runtime.md). The review covers recovery only.
