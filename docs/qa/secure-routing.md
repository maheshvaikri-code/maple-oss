# Secure routing qualification · 24 December 2026

[Design](../adr/185-secure-routing.md) · [Usage](../secure-routing.md) ·
[Review](../reviews/secure-routing.md) · [Security](secure-routing-security.md) ·
[Independent QA](secure-routing-independent.md)

The first live local test exposed cancellation on the broker thread.
Promoting the warning to a test error reproduced it. The session now
waits for the first completed task and gathers cancelled siblings.
Independent QA exercised concurrent admission at 128 queued messages.

The first remote run, fb6bc5d, stopped before alpha registered.
Python 3.14 refused the test issuer. The Mac strict-context regression
reproduced the error before updating the test certificate generator.

```text
ssl.SSLCertVerificationError: [SSL: CERTIFICATE_VERIFY_FAILED] certificate verify failed: Missing Authority Key Identifier (_ssl.c:1081)
1 failed, 1 deselected in 0.04s
22 passed in 0.18s
```

The last result covers the corrected secure transport and rotation tests.
The disposable broker restart closed both established clients. A new
connection with the retired leaf and current server trust failed, with
issuer refusal recorded by the broker. Replacement clients exchanged a
message. These credential rotation checks ran on the Mac.

## Three-host run · ac97c91

One wheel on three distinct host reports. SHA-256
`b3eece7ff5d3c55ecbce6fe16ee3b393749912cbc5bfa2763043386522dfbc13`.
The Mac ran a dedicated loopback NATS server. Alpha and the PostgreSQL
18.7 authority ran on aroora. Beta ran in the one capped cloud KVM job.
The preflight label standby identifies the second Linux machine only.
No standby database ran. Both agents used separate login credentials
and mTLS sessions through private SSH tunnels. All Linux activity used
the [site controls](../plans/three-host-pools.md). Run output follows.

```text
primary maple-three-trl24.scope postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
standby maple-trial-qhwmdbup.service postgres (PostgreSQL) 18.7 (Ubuntu 18.7-0ubuntu0.26.04.1) 3.14
preflight_passed 2.3.0.dev0+gac97c91
{'started': 'alpha'}
{'started': 'beta'}
{'peers': ['beta']}
{'peers': ['alpha']}
Error sending message: {'errorType': 'SEND_ERROR', 'message': 'No outgoing grant', 'details': {'messageType': 'PING', 'receiver': 'beta'}}
{'sent': False}
{'sent': True}
{'received': 'alpha'}
{'sent': True}
{'received': 'beta'}
{'retired': 'beta'}
{'peers': []}
Error sending message: {'errorType': 'SEND_ERROR', 'message': 'Secure route unavailable', 'details': {'messageType': 'PING', 'receiver': 'beta'}}
{'sent': False}
Error sending message: {'errorType': 'SEND_ERROR', 'message': 'Secure route unavailable', 'details': {'messageType': 'PING', 'receiver': 'alpha'}}
{'sent': False}
Could not withdraw secure registration, awaiting expiry
returning true from eof_received() has no effect when using ssl
{'drained': 'beta'}
{'clean': True, 'cpu_usec': 6397256, 'peak': 126398464, 'oom': 0, 'load': 6.14501953125}
returning true from eof_received() has no effect when using ssl
{'drained': 'alpha'}
{'no_active_registrations': True}
{'stopped': True}
{'clean': True, 'cpu_usec': 1582561, 'peak': 183140352, 'oom': 0, 'load': 0.14453125}
broker stopped and temporary credentials removed
trial complete 19.991
```

The first refusal used the wrong link. The two later refusals followed
retirement of beta while the synthetic endpoints were idle. This probed
application admission while connected. It does not substitute for
session eviction during key rotation. Withdrawal warned because the
row was already retired. The owner checked zero live registrations.
Both units were absent and inactive after each run and the controller
counted zero trial SSH clients. The SSL transport emitted an EOF warning
at shutdown. No production broker configuration changed.
