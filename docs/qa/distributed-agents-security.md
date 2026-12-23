# G5 security review · Distributed agents

**Pass for local implementation under [ADR-171](../adr/171-distributed-agent-requests.md).**
Security Reviewer · 2026-12-22 · [Brief](../briefs/distributed-agents.md)

## Boundary and failure handling

A publisher can forge presence and reply fields. Keep peers mutually trusted,
limit subject permissions, authenticate at the broker and protect transport.
The distributed waiter checks the intended recipient, sender and correlation
ID. Callers must use fresh IDs to avoid accepting stale replies. The example
also checks reply type and payload before printing. No change to policy
refusals, JSON decoding or NATS access controls.

The connection failure path uses the existing sanitized display URL.
Treat configuration and the raw exception attribute as sensitive. The
example reads the endpoint from the environment, validates the worker ID
with AgentID and uses a loopback default. The integration test invokes
Python with argument arrays and bounds subprocess waits. No new shell
evaluation, file paths, TLS override or executable deserialization.

Pending entries are local to active calls. Timeout, send failure and
cancellation run cleanup. The outbound queue limit does not cap the number
of concurrent callers or the inbound handler queue. Bound concurrency in
the application and payload size at the broker. This review excludes
untrusted tenants and availability under overload.

## Evidence

A pattern scan for private key headers, AWS and GitHub key formats and
URLs with passwords found zero matches in staged additions and zero in
additions across the three commits absent from local remote refs. Tracked
matches were two example.test fixtures and the AWS example key.

```text
$ /tmp/maple-oss-check-27461/bin/python -m pytest -o addopts= -q tests/agent/test_distributed_requests.py tests/broker/test_nats_agent_construction.py --tb=no
..................                                                       [100%]
18 passed in 0.37s
```

No dependency changes. Reused the [same environment's pip-audit output and
disposition](nats-agent-construction-security.md#dependency-audit).
The 55 findings in eight packages remain open. Refresh those packages and
repeat the audit before release. This sign-off excludes external release.

## Return route follow-up

**Pass under the same trust assumptions.** Reviewed Agent `ed956e4`,
NATS adapter `90341dc` and live test `2bb9580`. The adapter sets a
two-heartbeat grace period. A message cannot extend that deadline.
The worker waits using a monotonic clock, releases on shutdown and
passes the reply through the usual send checks once. An absent caller
can occupy the handler for two seconds per correlated reply. Keep publishers
trusted and limit load accordingly.

The new live test checks one worker invocation after the caller's initial
beacon. I reviewed that test and ran the offline command above plus a
fake-transport probe with the adapter's grace period and an absent route.

```text
18 passed in 0.36s
shutdown=False wait=2.005s
shutdown=True wait=0.000s
```
