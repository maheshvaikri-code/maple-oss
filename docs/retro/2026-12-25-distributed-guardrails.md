# Phase 5 retrospective · 2026-12-25

The [verification record](../qa/distributed-guardrails.md) covers the private backend and the original static compiler. The database change was serialized before the independent implementation packages. Fresh reviewers found timing risks after the initial tests passed. All findings were closed on the development branch.

- Separate time reads for related decisions can disagree at lease expiry. Classify one locked row at a single instant. Preserve the independent no-intent condition on every reclaim path.
- Checking a reviewer only at grant creation overlooked later permission changes. Revalidate at use. A lock wait can also outlive a registration. Keep the contested-grant and paused-registration cases in the regression suite.
- An ordinary exception leaves time for error handling. Exiting the worker after a flushed receipt exercised an actual lost acknowledgement. Maintain both cooperative failure and process loss drills.
- This implementation assumes trusted worker code and one PostgreSQL authority. The host still supplies scheduling, scoped deployment identities and external evidence for unknown effects. Branch execution is local to a single leased step. The next phase can surface these distinctions in Harness simulations and Observe traces.
