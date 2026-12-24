# MAPLE two-host verification kit

Build `2.3.0.dev0+g28cd905` · private evaluation only

The Mac ran the sender. A single Linux VM hosted a disposable PostgreSQL
primary and separate short-lived MAPLE worker processes. They executed a
synthetic task and replied to a durable message. Neither task required a
dedicated VM. There is no resident worker, VM scheduler or production
deployment in this kit.

## Start locally

Use the [kit rehearsal](site-qualification.md#local-rehearsal) to verify
checksums and install the wheel into an empty environment. Run commands
from the extracted verification directory so the site tools match the
wheel. The rehearsal uses PostgreSQL 17. The two-host trial separately
verified a PostgreSQL 18.7 primary. Never connect these tests to live data.

## Replay the two-host scenario

1. Use a private, disposable Linux cluster with server TLS verification,
   separate SCRAM logins and an authenticated private route. Keep its Unix
   socket private to the test owner. Pin both the wheel and the sources.
   Check each [toolchain](site-preflight.md). Two machines cannot satisfy
   the three-host gate.
2. Follow [workflow setup](site-workflow.md) and [exchange setup](site-exchange.md).
   For this combined trial use the same exercise ID and add only the two
   continuity_mail grants and owner operator grant to the workflow grants.
   Keep the sender and runner credentials on their respective hosts.
3. Confirm a wrong password fails. Submit the task and send the request from
   the client. Retain original receipts on the client. Require both verifies
   to report NOT_COMPLETE. Capture the workspace evidence and its digest.
4. Only on a dedicated disposable fixture, stop the test primary immediately.
   Verify loss of access, restart and compare the [snapshot](restore-evidence.md).
   Stop on any difference. Have the runner work the original task and
   reply to the original request. Verify, replay and verify from the client.
5. [Reconcile](reconcile.md) client receipts and expected grants. Require one
   run, one task, one request and one reply. Withdraw the sender's mail grant.
   Require a grant mismatch and FORBIDDEN for mail while workflow verification
   still succeeds. End the lab and check that its unit and tunnel are gone.

See [results](qa/two-host.md), [history](qa/two-host-history.md) and
[remaining enterprise checks](qa/enterprise-coverage.md). Repository links
inside the reports refer to the source checkout. Test data, private SSH
settings and the host-specific launcher are excluded.
