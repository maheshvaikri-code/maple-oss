# MAPLE enterprise controls · private build ded1614

Use the [qualification record](../qa/enterprise-controls.md) for scope
and verification. The GitHub qualification branch is a CI snapshot.
No merge, tag, package publication, Gold promotion or deployment.

| Artifact in dist | SHA-256 |
| --- | --- |
| MAPLE-enterprise-ded1614-mac-arm64-py312.zip | `070226e25a02d90237d42fcb5a806e7195fffa0c0ea6630d2fe1feeb73bb8a8f` |
| MAPLE-enterprise-ded1614-linux-x86_64-py314.zip | `33e0ccc70b1430f5b79c147c5b87b6106401ec713c60ae0688652f0dd2ae11e3` |
| MAPLE 2.3.0.dev0+gded1614 wheel | `a1a23d5751267bf9934687ae946c77d035bb4c601e9cfbe5bb24deb81dfb720d` |

Verify the digest before extraction. Follow START_HERE.md inside a new
private directory. The kits include dependencies, a source archive,
operator guides and the previous worker wheel in a separate directory.
The evidence ZIP includes the private reports and per-test status tables.
Keep it separate from the public branch.

## Use and rollback limits

- [Promotion](../automatic-failover.md) requires a trusted final watermark,
  complete receipts and continuous independent exclusion. The lab exercises
  local process control. Never infer an election from a network timeout.
- [Broker rotation](../fleet-rotation.md) stops two local listeners. A real
  deployment must inventory all listeners, proxies and clients and maintain
  independent isolation until every check passes.
- [Conditional workflows](../conditional-workflows.md) support one decision
  followed by a keyed effect. Use a provider that enforces deduplication.
- [Custody](../independent-custody.md) checks the current hold policy and
  full coverage. Operators own access controls, clock, pins and disposition.
- [Streams](../resumable-streams.md) resume after local ingest. Retain
  unconfirmed producer messages and deduplicate downstream effects.
- [Rollback](../rollback-rehearsal.md) covers the pinned pure echo worker
  on the current database. Freeze writes and reconcile before any change.
  Do not downgrade the schema or use a worker missing active controls.
