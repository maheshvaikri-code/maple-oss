# 237 • Distributed reporting with local custody

A read-only collector emits bounded aggregate frames over an operator-owned authenticated pipe such as pinned SSH. A coordinator binds each channel to one explicit tenant, workspace and cluster, applies local rules and writes the existing private journal. A shared filesystem would expose SQLite locking and directory authority across hosts. A new public listener would require separate provisioning. Keep the existing local snapshot reader and store. One writer per reporting cluster is an operational prerequisite. A stopped stream leaves an aging peer.

CISO G1 co-sign for private synthetic scope. Trusted operator owns channel and directories. No network listener, bearer propagation, arbitrary remediations or redirects. HTTPS targets are local test receivers. Only a current managed reviewer different from the requester may requeue a failed delivery.
Head of Data G1 co-sign for aggregate-only transport. No trace data, operator secrets or endpoint details in frames. Bounded operational queues and separate backup custody. Restored decisions must be reconsidered. No proof of zero data loss or partner delivery.

Use a separate local delivery queue and explicit polling of the retained outbox. Deduplicate by stable ID across process restarts. Receiver-side idempotency is required after ambiguous sends. Queue state and journal backups have independent lifetimes.
