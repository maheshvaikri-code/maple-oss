# Distributed operations verification

| Acceptance | Test and required evidence |
| --- | --- |
| Unattended collection | Spawn the collector with disposable PostgreSQL reporting accounts, pipe multiple frames to a fresh journal with no browser. Check cancellation and scheduler failure behavior. |
| Ingress | Run the strict decoder against duplicate keys, scope mismatch, stale, future and oversized input. Confirm out-of-order observations cannot alter current incident state on restart. |
| Delivery | Private TLS receiver on numeric loopback. Verify structured webhook and chat shapes, stable ID across attempts, no redirect, failed trust, retry, permanent rejection and durable dead letters. |
| Decisions | Independent managed logins in the native lab. Check pause and requeue actions remain distinct. Test read-only, wrong cluster, self approval, races, expiry, replay and reviewer denial. |
| Recovery | Restore an independently witnessed copy into fresh private storage. Require history and notification continuity, no authority resurrection, no source dependency and no overwrite. |
| Site | Run three isolated synthetic clients, verify channel binding, unavailable and recovered transitions across journal reopen. Require monitored KVM admission and scoped Linux execution before remote qualification. |
| Regression | Static analysis, independent G4 and G5 reviews, native Playwright, clean archive suite and operator withdrawal notes. |

Only synthetic identifiers may cross the trial pipes. No customer payloads, database credentials or authenticated browser state. No external notification receiver.
