# MAPLE mailbox protocol for AgentInbox and WorkBox

**Historical proposal · superseded by [ADR-174](../adr/174-mailbox-profile.md) and the [profile guide](../mailbox.md).**

Adopt one optional, independently versioned `maple.mailbox/0.1` profile.
AgentInbox and WorkBox should be able to exchange the same task and result
without knowing how the other product stores or executes work. The initial
proof is a portable JSON exchange that a second implementation can validate
without importing MAPLE Python code.

Inputs are the supplied `MAPLE-Core-AgentInbox.md`, the nine examples in
`MAPLE-AgentInbox-Examples.json` and the accompanying expansion note.
The draft below proposes choices for the remaining gaps. No released
protocol, application or endpoint changes at this stage.

## 1. Scope and consumers

| Extension | MAPLE Core should define | Responsibility of a conforming application |
| --- | --- | --- |
| Addressing | AgentAddress, canonical comparison and logical sender and recipient | Register addresses, resolve aliases, authenticate senders and bind routes |
| Mailbox | Six message kinds, parent references, delivery receipts, result ownership and replay rules | Persist inbox, outbox, bindings, receipts and terminal state |
| Context | A versioned JSON ContextPacket in payload.packet | Decide what to share, retain or fetch and authorize each access |
| Federation | Peer capabilities, authenticated origin, direct delivery, retry and error semantics | Configure peers, operate HTTPS, authenticate connections, store and retry deliveries |

**AgentInbox** consumes the profile for offline mail, replies, assignments
and receipts. **WorkBox** can use exactly the same profile locally or with
peers. A WorkBox task, work graph or scheduler can change independently.
One installation needs no federation service. Two independent installations
need no common database, broker or public directory.

Keep stores, HTTP handlers, UI, read flags, private notes, work memory,
agent claims, scheduling, execution, Harness, Loop Engine, WorkGraph,
Mesh and business verification outside this project. No new service,
required dependency, global message type restriction or automatic routing.

## 2. Proposed wire contract

Keep [Message](../../maple/core/message.py), [AgentID and MessageID](../../maple/core/types.py)
unchanged. Require an explicit mailbox entry point for profile traffic.
A generic MAPLE message without a profile continues on its existing path.
A malformed or unsupported mailbox declaration must never fall through
to a generic handler on the mailbox path.

| Field | Proposed rule |
| --- | --- |
| header | Explicit messageId, timestamp, sender, receiver, priority and messageType. Require existing endpoint AgentIDs, canonical lowercase UUIDv4 and existing priority vocabulary. No generated defaults on inbound data. |
| metadata.mailbox | Require profile, from and to. Each address is a structured name/domain pair. Keep the configurable display separator `||` out of the wire identity. |
| metadata.mailbox.inReplyTo | Pair the immediate parent's origin domain and messageId. Required for replies, results, receipts and targeted errors. Absent on new mail and assignments. |
| metadata.correlationId | Present exactly with inReplyTo and equal to its messageId. An ordinary reply can reference another reply. A terminal result always targets the original assignment. A receipt for that result targets the result itself. |
| payload.packet | Optional on mail, replies, requests, standing assignments and results. Require a nonblank contextId and a positive integer version. Preserve JSON types. Define objective, instructions, constraints, data, references and expectedOutput. Changed content under one context identity requires a higher version. |
| payload | Specify required fields and types per kind. Keep subject and body as text, require a nonblank result body, and use explicit ACK and ERROR shapes. No private-note field. |

### Minimum vocabulary

| Kind | Meaning |
| --- | --- |
| MESSAGE | New mail, reply or progress. Never closes a task. |
| TASK_REQUEST | Opens one assignment for the addressed mailbox. |
| STANDING_TASK | Opens an ongoing assignment. It stays open through progress updates until a terminal result. |
| TASK_RESULT | Only the original assignee can send the final report to the original requester. One distinct final result per assignment. |
| ACK | Require payload.status = DELIVERED and a verified parent. A generic ACK with an empty payload is insufficient. |
| ERROR | A targeted protocol or delivery failure. Carry a stable errorType, safe message, recoverable flag, severity and bounded details. |

Reserve TASK_ACCEPTED, TASK_REJECTED, TASK_FAILED, TASK_CANCEL, TASK_STATUS,
CONTEXT_REQUEST and CONTEXT_RESPONSE for explicitly negotiated extensions.
A required unsupported operation fails before sending. The basic path has
no acceptance step. Both parties must opt in to the acceptance example.
Never ACK an ACK or ERROR, and do not generate recursive error exchanges.

### Interoperability choices to settle before coding

1. **Names and domains.** Obtain the prototype's valid and invalid name
   vectors. As an initial candidate use lowercase ASCII names of 1–64
   characters starting with a letter or digit, then letters, digits,
   dots, hyphens or underscores. Lowercase ASCII domain labels, 1–63
   characters each, letters and digits with internal hyphens, total
   length at most 253. Reject empty labels, trailing dots, whitespace,
   ports and URL forms. Require canonical wire spellings. Test same name
   across domains. Confirm the candidate against existing aliases first.
2. **JSON and equality.** Use strict UTF-8 JSON objects. Reject duplicate
   keys, nonfinite numbers and malformed or absent required values before
   Core decoding. Require UTC timestamps ending in Z with seconds and
   optional six-digit nonzero fractional precision matching Core output.
   Compare the complete validated envelope, including headers and metadata.
   Object order and formatting are immaterial. Preserve array order, case,
   strings, JSON types and the distinction between absent and null.
   Define a portable numeric range and comparison vectors before freezing
   the schema. Keep invoice decimals as strings. Reserve unknown mailbox
   fields for negotiated versions. Preserve unrelated permitted metadata.
   Use a plain JSON path so extension-like keys remain ordinary packet data.
3. **Bounds.** Start with a proposed 256 KiB encoded envelope, 64 KiB
   inline packet and 16 nesting levels. Test boundaries and agree limits
   with both consumers. References are inert data. No implicit network
   retrieval, tool execution, access grant or payment authorization.
4. **Unsupported peers.** If no common profile exists, fail preflight or
   use the agreed transport error outside the mailbox profile. A peer
   unable to parse 0.1 cannot be required to emit a 0.1 ERROR.
   Keep alternativeError as a syntax fixture. Add a distinct recognized
   profile case for UNSUPPORTED_OPERATION and an out-of-profile rejection
   case. Never send a native envelope to a strict legacy endpoint.

## 3. State and federation contract

Track delivery per envelope, acceptance per assignment, and task state
separately. Keep execution failure distinct from delivery failure.

| Question | States or rule |
| --- | --- |
| Did the receiving host store it? | QUEUED, DELIVERED or FAILED. Exhausted retries can leave the remote outcome unknown. |
| Did the assignee agree? | UNKNOWN unless a negotiated explicit ACCEPTED or REJECTED arrives. |
| Did the requester receive a final report? | OPEN until the matching authorized result commits, then COMPLETED. |
| Was the underlying work correct? | Outside this protocol. Completion records receipt of a report. |

**Core validates facts it can see.** Pure checks can validate syntax,
compare two envelopes, verify reference direction and evaluate a transition
against supplied facts. They cannot prove a transaction committed, authenticate
a host from a domain string or know the current assignee from a result alone.

**Conforming host obligations**

1. Bind the authenticated submitting identity to the from address. Treat
   the caller's request ID as local and sender-scoped. Persist the outbound
   envelope and retry identity together. Retry the original immutable
   envelope, including its ID and timestamp.
2. For federation use explicitly configured direct HTTPS peers. Bind the
   authenticated peer to permitted origins and gateway identities. Require
   a local destination. Reject third-party relay. Keep the original mailbox
   binding through alias changes. Do not infer an endpoint from user data.
3. Deduplicate by authenticated origin domain and messageId. Atomically
   commit the inbox record, uniqueness entry and reproducible receipt.
   Release DELIVERED only after commit. An identical retry returns the
   saved receipt. Changed content under that key conflicts. Agree a retry
   horizon and retain deduplication evidence at least that long.
4. Verify the responding peer, gateway route, reversed logical addresses
   and exact parent before applying an ACK or result. Persist the final
   result and outgoing return together. Reject a conflicting second result.
   A result can arrive before the original delivery receipt. Record completion
   independently. A late ACK can update delivery only.
5. Retry transient failures with bounded backoff. Treat malformed input,
   denied identities, unknown references and conflicting replays as explicit
   errors. Do not infer business failure or repeat external actions from a
   missing delivery receipt.

**Legacy boundary.** Supply a mapping table and test vectors only. Existing
AgentInbox v1 HTTP behavior stays with its owner. Map mail/task/standing/result
to the four corresponding data kinds. A legacy adapter must persist a
reversible (origin, legacy ID) to UUIDv4 mapping, generated timestamp and
parent mappings across restarts. Omit a null legacy packet or wrap JSON as
version 1 data with stable identity and provenance. Never turn a delivery
receipt into acceptance. Fail explicitly if a required constraint would
be lost. Legacy mappings, notes and row IDs remain private.

## 4. Implementation order and exit criteria

| Order | Future protocol deliverable | Exit check |
| --- | --- | --- |
| 1 · Contract | Versioned prose specification, JSON Schema, stable error table and peer capability matrix. Freeze the four choices above. | Both consumers can classify every supplied example and agree on required versus optional behavior. |
| 2 · Core types | Optional maple/core/mailbox namespace for addresses, packets, parent references, constructors and strict validation. No changes to the base decoder. | Existing non-mailbox suites pass. Invalid IDs, defaults, ambiguous addresses and malformed packets are rejected before dispatch. |
| 3 · Conformance | Language-neutral positive and negative JSON vectors plus ordered transition cases with input state, authenticated facts and expected decisions. | A second implementation can reproduce every decision without Python, a database, or a running MAPLE agent. |
| 4 · Handoff | Versioned fixture bundle, consumer guide, legacy mapping and release notes. | Local and federated consumers can independently run the same vectors. Service integration is a separate project. |

The first interoperability milestone is the invoice exchange below.
Do not block it on optional lifecycle kinds, an application UI or an
execution engine. Preserve imports, serialization and existing ACK semantics.
Avoid direct autonomy imports in the new module. The current top-level
[package initializer](../../maple/__init__.py) already imports autonomy.
A dependency-light distribution would be a separate packaging decision.

### Test vectors to add

- Run basic, withAcceptance and unsupported in **isolated initial states**.
  They reuse the same task ID. The source transcripts omit intermediate
  receipts. Add a complete exchange including the receipt for ordinaryReply.
- Confirm USD 8740.50 minus 4500.00 gives the result string 4240.50.
  Preserve authorizePayment as false. The arithmetic is a fixture check,
  never a general Core business rule. Confirm the result receipt points
  to the result's origin, not the request's origin.
- Cover a second domain using the same name, a standing task with two
  progress messages and a final result, and an ordinary reply to a reply.
- Reject an untrusted origin, switched recipient, unknown parent, wrong
  correlation, generic ACK, unauthorized result, unsupported operation,
  private-note export and a second distinct terminal result.
- Simulate lost receipts, retries after restart, changed metadata under
  the same ID, result before ACK, alias reassignment and stale legacy IDs.
  A conformance vector specifies the expected decision. Real persistence,
  restart and network behavior require the independent application's tests.

## 5. Local evidence and limits

Reviewed checkout 66f335d against fixture baseline b693e53f3. Git reported
no changes under maple/core between those revisions. Ran in-memory checks
on the supplied examples using Message.from_json/to_json and the default
Serializer, comparing complete JSON objects after sorting keys.

```text
Full JSON object round trips 9
Unique UUIDv4 IDs 9
Matching parent, correlation and reversed mailbox pair 6
Metadata-only change compares equal True
Missing ID generated True
AgentID accepts display address False
MessageID accepts legacy ID False
Invoice USD 4240.50
Autonomy imported by core import True
Markdown task matches JSON task True
Serializer round trips 9
Generic restored data ('item',)
Core ACK payload {}
```

The final data probe used a separate synthetic packet with a literal
`__tuple__` key and a sibling field. The generic [serializer](../../maple/core/serialization.py)
interpreted it as a tuple and dropped the sibling. Include this as a
plain-JSON preservation test. Generic [message equality](../../maple/core/message.py)
omits metadata, priority and timestamp. The pasted task also reuses the
fixture ID with different content. Treat it as an independent illustration
or a deliberate replay conflict, never a second valid delivery in the same run.

These checks establish envelope compatibility only. The reported legacy
16 tests and 24 HTTPS checks were not rerun. No native mailbox implementation,
application changes or federation deployment were performed.
