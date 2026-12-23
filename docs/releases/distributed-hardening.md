# Distributed local development kit · December 23

Project Reviewer sign-off for the local increment described in the
[brief](../briefs/distributed-hardening.md). See [qualification](../qa/distributed-hardening.md)
and [integration instructions](../distributed-hardening.md).
The existing additive development version convention identifies the clean
source archive. The wheel and sdist stamp 2.3.0.dev0+ge3189f4 in a
temporary copy. The repository version and public releases are unchanged.
The kit adds standalone guides and quickstart to the source and builds.
Use source.tar.gz for repository-relative references.

## Verification

The CI configuration requires the broker and driver by pinned hashes.
Both downloads matched locally. Hosted CI has not run. The development
kit was extracted and installed in a fresh environment.

```text
8ee04c28512de52aa4e885f071a8faabbd39bafefcb76929d06b0ab7dd5ba109  dist/MAPLE-distributed-e3189f4.zip
MAPLE v2.3.0.dev0+ge3189f4
Optional modules imported
Quickstart passed
```

## Rollback and open gates

Stop new handoffs and drain or pause existing work. Preserve checkpoints,
grants, receipts and collector files. Disable the new clients, keeping
the prior environment separate. Reconcile external effects and in-flight
ownership before resuming. Never silently switch protected traffic to
ordinary NATS. No downgrade migration or deletion is part of this kit.

Before production, verify separate hosts, identity provisioning and
revocation, independent fencing and retention procedures. Run hosted CI
and the deferred full-rate soak on the chosen release candidate. No
tag, external publication or deployment is authorized by this record.
