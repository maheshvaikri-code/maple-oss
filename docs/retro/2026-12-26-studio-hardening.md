# Phase 15 retrospective • 2026-12-26

## Facts

Class L. The shared directory, approval inbox, SCIM metadata and integration tests landed on feat/studio-hardening. Two repository runs completed in about five minutes each. The [test record](../qa/studio-hardening.md) separates manual probes, browser verification and regression. Local synthetic qualification only. The two G4 findings are closed in 1a60de9 and e963db7.

## Keep

Freeze the directory contract before splitting work. Verify access through separate server processes in addition to in-process assertions. Use a fresh database for recovery. Examine exported bytes after retention. The storage test caught a reset of SQLite secure deletion on image load. The fix reapplies the setting after deserialization.

## Escapes and causes

- Login spacing was lost → normal HTML whitespace collapsed → labels shared ordinary text styles → the form accepted consecutive spaces → test logins were single words → browser coverage checked the assignment without comparing rendered text. Preserve whitespace in both review surfaces and assert innerText in the shared browser walk.
- Outages became client errors → SCIM caught ValueError → the adapter used the same exception as invalid inputs → the database layer hid transport detail → the outage test only asserted denial → the protocol mapping had no outage case. The dedicated unavailable exception and real database outage test now check both discovery and Users.

## Follow-up

Keep exact rendered identifiers and transport error classification on future review checklists. The two tests above are the automated amendments. No doctrine change. A complete authenticated image simplifies atomic updates but makes write cost grow with history. Set capacity alarms and qualify a migration path before site use. No risk acceptance, external deployment or live user processing was authorized.
