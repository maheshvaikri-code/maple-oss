# 283 · Dedicated local synthetic execution recovery

Opt in with `python -m tests.studio_lab --unified --graph-home PATH --recover-graphs`. Preserve the existing graph-home behavior when omitted. Use a dedicated PostgreSQL cluster for each development or staging scope. Use private ephemeral sockets. Reject mismatched or unsafe storage. Only reuse a trusted directory made by the launcher. The owner controls both data and executables. Use no production listeners or external credentials.

Keep the run table, events and pinned plans in PostgreSQL. Do not replay inputs or persist session keys. Restart with no active releases. Require proposal of the identical saved version and pin and a new reviewer decision before a replacement worker may claim anything. Expire pending approvals and outstanding leases at startup, preserving dispatch uncertainty. Preserve revocation and run ID uniqueness. Keep other Studio workloads temporary. The data owner retains synthetic data through the exercise and is responsible for backups and disposal. No automated deletion.

Security and data governance apply to local trusted storage. Node handlers remain fixed. A monitored remote drill may exchange only synthetic primitive values with bounded subprocesses through private SSH pipes. It must not export storage, approval keys or database credentials.
