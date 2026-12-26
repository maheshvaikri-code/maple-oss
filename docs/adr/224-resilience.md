# ADR 224 · Bound work at admission

Accepted for local engineering. Security review at design time requires admission before thread creation and TLS negotiation in the worker. Overload closes an unparsed connection without assuming the peer speaks HTTP. Apply finite socket waits and a request ingress deadline. Quiesce before closing. An active synchronous callback can survive the grace period, so disconnects cannot authorize an automatic retry.

Use generation-aware breaker accounting and a bounded delayed retry scheduler. Preserve the existing explicit retry API and typed failures. Do not retry requests inside RunClient. Keep resources per listener or executor, with no shared global queue and no new dependency. Tests must observe denial, recovery and shutdown under contention.
