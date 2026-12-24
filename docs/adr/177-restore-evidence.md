# ADR-177 · Compare a fenced workspace with a separately held reference

A row count misses changed permissions and results. Exporting raw data
would create another sensitive store. Use a small versioned manifest with
a count and a deterministic SHA-256 digest for each complete category.
Use a single read-only repeatable-read PostgreSQL snapshot. Require a
trusted operations login, table visibility and a scoped operator grant.
Assume a trusted schema and server. No application login gains new access.
The full continuity installation is required. Missing tables are errors.

The reference comes from a quiescent trusted authority. A separate trusted
operator records the exact manifest byte digest outside the backup domain,
bound to the intended workspace and cutover. Verify that pin before any
comparison. A digest held alongside an untrusted file cannot prove its
origin or age. Operators protect the manifest, which can expose membership
or low-entropy values through inference. No credentials or raw rows in
reports. The data owner controls retention until recovery is reconciled.
Exclude transient discovery beacons. Never treat equality as permission to
resume. Check independent client receipts, external actions, identity
inventory, topology and writer fencing separately.
