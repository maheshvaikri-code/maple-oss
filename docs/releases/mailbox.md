# MAPLE mailbox local evaluation build

## Entry and scope

The [brief](../briefs/mailbox.md) maps M1–M5 to the
[qualification record](../qa/mailbox.md). The [review](../reviews/mailbox.md),
[security review](../qa/mailbox-security.md), [independent checks](../qa/mailbox-independent.md)
and [revision 3 exchange](../qa/mailbox-legacy.md) cover the protocol boundary.
The nested private-field finding is closed. No new service, dependency,
application edits, database migrations or changes to existing Message APIs.

Use profile maple.mailbox/0.1. The Python preview follows the existing
2.3.0.dev0+g convention with source d2f9d9a. The source snapshot excludes
an unrelated working-tree README edit. Stamp the development version only
in the isolated build directory. The changelog remains under Unreleased.
The accompanying guide and QA evidence are separate from the source snapshot.

## Local handoff

- The protocol ZIP includes both schemas, the original examples, test
  vectors, guide, license and SHA-256 manifest.
- The Python ZIP also includes the wheel, source distribution, offline
  task and receipt example, reference conformance test and QA report.
- Use the [integration guide](../mailbox.md) in a fresh environment.
  Test dependencies are optional. Preserve the peer and mapping state
  outside the SDK for the lifetime of outstanding messages.
- To roll back, stop new profile submissions, drain or pause in-flight
  exchanges, preserve duplicate records and mappings, then restore
  the prior SDK environment. Do not silently resend as revision 3.

This local evaluation carries no release tag, registry upload, deployment,
cross-machine certification or full-rate 24-hour soak.

Project Reviewer sign-off · M1–M5 passed for local evaluation on December 23.

## Final ZIP verification

```text
09ae88749014ecf405dfd53030567944cf9ae66dce5a8040a94b2cad3d76477e  dist/MAPLE-mailbox-d2f9d9a.zip
9cc6025ad02edcd39ed4b6b3402f6c9b8261fb251822ac44e132d81e51eb8849  dist/MAPLE-mailbox-protocol-0.1-d2f9d9a.zip
MAPLE v2.3.0.dev0+gd2f9d9a
Verified base wheel, packaged files and 9 complete envelopes
...........................                                              [100%]
27 passed in 0.17s
```
