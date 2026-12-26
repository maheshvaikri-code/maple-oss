# Connect Phase 8 private handoff

The Project Reviewer approved private synthetic use. [Guide](../connect-phase8.md) · [Results](../qa/connect-phase8.md) · [Reviews](../reviews/connect-phase8.md)

Candidate 46e418c on feat/maple-connect includes all executable changes. The staged build uses 2.3.0.dev0+connect.46e418c to distinguish additive preview features from the repository's published version. Only staging metadata was stamped. Subsequent commits record verification. The local ZIP includes the wheel, fixture dashboard, Connect source excerpt, trials, tests and operator documentation. No hosted CI, tag, release registry, public distribution or deployment. The private preview has no live provider qualification or production failover approval.

After fresh extraction, the instructions verified the wheel and installed offline into an empty target. Confirmed the imported module was under that target. Ran inventory, both standalone trials, guide examples and the Connect suite against the installation.

```text
maple_oss-2.3.0.dev0+connect.46e418c-py3-none-any.whl: OK
Successfully installed maple-oss-2.3.0.dev0+connect.46e418c
2 workers, 4 synthetic operations, stale registry refused
Untrusted certificate rejected before HTTP, 2 verified KV reads, rotation observed
All guide examples passed
1135 passed in 1.78s
Private trial and extracted test installation retired
No errors detected in compressed data of dist/maple-connect-phase8-46e418c.zip.
7e05158a20489c48e8cd11b83465e2ff2c9a6b7150de9d02c2e520007761532d  dist/maple-connect-phase8-46e418c.zip
974359837ab8b37be32e854eb16676930a47e873d32122867eefa6724ff8b7fa  maple_oss-2.3.0.dev0+connect.46e418c-py3-none-any.whl
```

To withdraw the preview, stop issuing distributed registries, drain outstanding actions, reconcile uncertain outcomes and retire the isolated store and work directory. Never route actors to a less restrictive registry during an outage.
