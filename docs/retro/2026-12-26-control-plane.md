# Phase 10 retrospective • 2026-12-26

All five internal criteria have evidence. No known acceptance defect escaped
review. The version check at acknowledgement matters even when every request
fetches its own policy. The blocked PostgreSQL session test demonstrated that
the original version could change while admission waited. Keep this ordering
test when optimizing writer contention.

The separate HTTPS and database suites fit different installed dependencies.
The installed-package check joined both and exercised loss of schema access.
For a future release gate, include that combined probe in a job with both
security and durable extras. Use short explicit pytest parameter IDs when
requiring named evidence. Long automatic IDs caused a lint failure during
this iteration, fixed before full regression.

Each central acknowledgement currently serializes and counts retained rows.
Measure queueing and decision latency against realistic tenant sizes before
making throughput claims. A single-machine exercise cannot establish remote
database availability or issuer propagation times.
