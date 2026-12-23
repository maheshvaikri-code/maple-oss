# Mailbox protocol review · G4

**Code Reviewer · 2026-12-23 · Pass after correction**

Reviewed the protocol changes from `f7a2f8b` through `30c24db` and the
working tree, including the packet fix and integration guide. Scope follows
the [brief](../briefs/mailbox.md), [plan](../plans/mailbox-build.md) and
December 23 protocol decisions. The root README was outside this review.

## Findings

| Severity | Location | Observation | Resolution |
| --- | --- | --- | --- |
| Major | `types.py` ContextPacket and `legacy.py` encode_local_request | Nested privateNotes survived native, local and peer serialization. Metadata and ERROR details already rejected equivalent keys. | Fixed in the reviewed tree. The shared recursive check runs after bounded JSON validation. Regression coverage includes references, import, export and absence of mapping writes. |

## Evidence

I used the test task builder in `tests/mailbox/test_legacy.py` with a
version 1 packet containing `{"data":{"privateNotes":"internal"}}` and
contextId `context`. I checked whether the bytes contained `internal`
for encode_message, encode_local_request using the inner data as its packet,
and LegacyAdapter.to_legacy, printing the protocol code on failure.
The initial output was

```text
True
True
True
```

The identical probe after correction produced

```text
INVALID_PAYLOAD
INVALID_PAYLOAD
INVALID_PAYLOAD
```

The local Python 3.12 environment produced

```text
$ python -m pytest -o addopts='' -q tests/mailbox
........................................................................ [ 38%]
........................................................................ [ 77%]
.........................................                                [100%]
185 passed in 0.07s
```

The test environment lacked jsonschema. I used the separate offline
check-schema environment to run Draft202012Validator.check_schema on both
schemas and validate every example and embedded packet. The probe printed

```text
envelope 9
packet 2
```

## Scope and verdict

Checked address normalization against revision 3, strict decoding before
Core construction, packet and transport bounds, peer and parent binding,
full-envelope comparison, replay after restored mappings and independent
result and receipt transitions. The optional namespace and package data
leave generic Core dispatch unchanged. No open major or blocking findings.

Reserved keys catch marked notes only. Hosts still authorize all content,
authenticate peers and persist transaction state before acknowledging.
Full compatibility and installation checks belong to G5.
