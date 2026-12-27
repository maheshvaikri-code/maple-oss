# Independent verification of Phase 19

QA Engineer · 27 December 2026 · macOS Python 3.12.16 · 0e81e54..24e2c5e

## Focused checks

Private disposable PostgreSQL, SQLite, pipes and loopback TLS only. The native browser run, final archive regression and security sign-off belong to separate checks. The site report records the monitored trial and subsequent offline replay. I did not repeat remote operations.

~~~text
$ python -m pytest -p no:cacheprovider -q tests/test_studio_{dispatch,fleet,recovery,stream}.py
collected 73 items

tests/test_studio_dispatch.py ...................                        [ 26%]
tests/test_studio_fleet.py ..                                            [ 28%]
tests/test_studio_recovery.py .................                          [ 52%]
tests/test_studio_stream.py ...................................          [100%]
============================== 73 passed in 6.85s ==============================
~~~

Pytest also emitted the asyncio default fixture scope deprecation warning.

| Brief | Result and evidence |
| --- | --- |
| 1 | Reporting process emitted two frames without a browser. Scheduler tests covered delay, cancellation and recovery. An independent collector run against missing Unix sockets showed unavailable sources and stopped cleanly during the 30-second wait. |
| 2 | Stream and process tests rejected duplicate keys, repeated observations and wrong scope. I crossed frame lengths 4095, 4096 and 4097 with ages 119999, 120000 and 120001 ms. Only lengths up to 4096 and ages up to 120000 succeeded. |
| 3 | Local TLS tests verified webhook retry identity, chat format, redirect rejection and CA mismatch. Queue tests exercised claim loss, restart, capacity and quarantine. |
| 4 | Queue tests exercised competing decisions, expiry, role, scope, replay, self-approval and denial. Managed login checks are separate. |
| 5 | Witness, lost-source restore, competing publishers, pauses, journal proposals and ID preservation passed. Cross-store revocation failed in the independent drill below. |
| 6 | Local restart and failure exercised here. See [site evidence](studio-distributed-site.md) for the three-host transport trial and its scope limits. |

Independent probe output

~~~text
[('runtime', 'unavailable'), ('policy', 'unavailable'), ('observe', 'disabled')]
SIGTERM exit 0
frame trials 9/9
~~~

## QA-19-1 · High · Returned to G3

Create a fleet journal with the test rule map, a disposable profile and a loopback Receiver. In its queue ingest one east notification, return a permanent failure and request requeue as an author. Save the pending ID. Back up and restore the journal into a new path with the correct witness. Open the existing queue using the restored store and the same receiver. A different reviewer can still allow the saved ID before expiry.

~~~text
pending survived True
old request approved {'queued': 1, 'inflight': 0, 'dead': 0}
~~~

The journal clears its own proposals. The independent queue still allows a prior decision to authorize another attempt against a recovered journal. Require a regression proving that reconnecting the old queue cannot carry over an actionable proposal. Reconcile preserved notification IDs before resuming delivery.

## Reverification at c7fb33f

**QA-19-1 closed. Focused QA passes.** The original queue still showed the pending ID when reopened against the original journal. I repeated the reproduction twice, first restoring into a different path and then restoring at the original path after moving the old journal offline. Both refused the prior queue. Neither fresh queue accepted the earlier ID. The regression is `test_restored_journal_refuses_prior_queue`.

~~~text
restored Invalid delivery scope or clock
restored fresh queue rejected old request
live Invalid delivery scope or clock
live fresh queue rejected old request
~~~

With MAPLE_REPORT_USER, a nonexistent Unix socket now fails startup with exit 1. I confirmed that the database driver classifies that configuration as UNSAFE_SOCKET. A private bound socket refusing connections exercised the unreachable-source path. The collector emitted a frame and exited cleanly on SIGTERM.

~~~text
[('runtime', 'unavailable'), ('policy', 'unavailable'), ('observe', 'disabled')]
SIGTERM exit 0
$ python -B -m pytest -p no:cacheprovider -q --no-cov tests/test_studio_{dispatch,fleet,recovery,stream}.py
collected 75 items

tests/test_studio_dispatch.py ....................                       [ 26%]
tests/test_studio_fleet.py ...                                           [ 30%]
tests/test_studio_recovery.py .................                          [ 53%]
tests/test_studio_stream.py ...................................          [100%]

============================== 75 passed in 4.95s ==============================
~~~

This verdict covers the focused local checks. Full regression, browser and security results remain separate.
