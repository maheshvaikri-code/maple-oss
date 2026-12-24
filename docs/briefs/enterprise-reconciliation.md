# Enterprise reconciliation · Class L

Continue Phase 6 after ADR-177. Operators must detect losses even when
an old reference matches a restored database. Scope is MAPLE Core only.

- E1. Compare independently recorded run, mail and reply acknowledgements
  and exact current workspace grants with a fenced database. Reject
  untrusted, empty or malformed inputs and unauthorized reads.
- E2. Verify an independently pinned administrative audit sequence, report
  gaps and alteration, enforce retention and holds in archive eligibility,
  and prove archive round trips without deleting records.
- E3. Exercise active session revocation, replacement credentials and
  former writer fencing across two PostgreSQL instances with a committed
  receipt surviving promotion. Provide an operator path for separate hosts.
- E4. Ship locally verified artifacts and tests. Preserve installed APIs,
  SQL, applications and dependencies. No automatic resume, deletion,
  deployment or full-rate soak. Document independent-site prerequisites.
