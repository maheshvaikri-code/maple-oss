# MAPLE mailbox profile 0.1

For AgentInbox, WorkBox and independent implementations. Use
`maple.mailbox/0.1` when both parties have configured this profile.
The profile is optional and has its own version. Existing MAPLE messages,
broker behavior and API versions are unchanged.

## Run the local kit

The protocol-only archive contains the guide, fixtures and schemas.
Use the conformance resources section to test a non-Python implementation.
The steps below apply to the full Python kit.

From the extracted kit directory in a fresh Python 3.12 virtual environment,
verify the checksums, install the wheel and run the example. The script
exits silently on success. It simulates both sides of a task and receipt
in memory. No service or credentials are needed.

```sh
shasum -a 256 -c SHA256SUMS
python -m pip install ./*.whl
python quickstart.py
```

For the optional conformance run, install pytest in the test environment
and run `python -m pytest -q test_conformance.py`. Other languages can
consume the files in `spec/` directly.

## Start with an address

```python
from maple.core.mailbox import AgentAddress

agent = AgentAddress.parse("research#AROORA.AI")
assert str(agent) == "research#aroora.ai"
assert agent.url_component() == "research%23aroora.ai"
assert agent.to_dict() == {"name": "research", "domain": "aroora.ai"}
```

Use one ASCII number sign. Percent encoding belongs only at a URL component
boundary. A name starts with a lowercase ASCII letter and continues with
up to 47 lowercase letters, digits, dots, underscores or hyphens. A domain
has at least two ASCII labels and at most 253 characters. Each label has
1–63 letters, digits or internal hyphens. Normalize domains to lowercase.
Compare both components. Names alone and local gateway IDs do not establish
mailbox identity. Keep aliases bound to the original pair for the exchange.

## Normative envelope

Use UTF-8 JSON and a maximum of 262,144 encoded bytes per native envelope.
Reject duplicate object members, malformed Unicode, more than 16 nested
containers, non-finite numbers and integer tokens outside ±9007199254740991.
Decode fractional and exponent tokens as binary64. Rounding or underflow
can make distinct tokens equal for duplicate detection. Keep identifiers
and exact decimal amounts as strings. Object member order
and layout whitespace have no significance. Preserve array order, JSON
types, spelling and the difference between missing and null. Use plain JSON
for this profile. Generic MAPLE serialization supports tagged Python
values and may reinterpret keys such as `__tuple__`.

- Require exactly header, payload and metadata at the top level.
  Only metadata permits unrelated application fields. Include those
  fields in duplicate comparisons. The legacy adapter rejects additional
  native metadata it cannot represent.
- Require header.messageId, timestamp, sender, receiver, priority and
  messageType. Use canonical lowercase UUIDv4, UTC timestamps ending in
  Z, valid local AgentIDs and HIGH, MEDIUM or LOW priority. Use seconds or
  exactly six fractional digits when microseconds are nonzero.
- Require metadata.mailbox with profile, from and to. Each address is
  exactly a name/domain object with canonical lowercase domain. Keep
  `research#aroora.ai` and legacy strings out of these fields.
- A response gets a new ID. Put the parent's origin domain and messageId
  in metadata.mailbox.inReplyTo. Repeat that ID in metadata.correlationId.
  Omit both fields for new mail and new assignments. The origin is the
  parent's logical sender domain. A result always refers to the original
  assignment, even after progress messages. Its delivery receipt points
  to the result.
- Require payload. For the four data kinds include text subject and body
  and optionally packet. A result body must contain non-whitespace text.

| Message kind | Meaning |
| --- | --- |
| MESSAGE | New mail or a reply. A progress reply leaves the task open. |
| TASK_REQUEST | Opens a one-time assignment. |
| STANDING_TASK | Opens an ongoing assignment. Updates alone never close it. |
| TASK_RESULT | The assigned mailbox returns a terminal report to the requester. |
| ACK | Confirms committed delivery of the referenced envelope only. Payload contains only status DELIVERED. |
| ERROR | Targeted protocol or delivery failure. No business outcome is implied. |

An ERROR payload requires exactly five fields. Use an `errorType` matching
`[A-Z][A-Z0-9_]{0,63}`, a nonblank `message`, a `details` object, a boolean
`recoverable` and a `severity` of HIGH, MEDIUM or LOW. Disclose only
details the authenticated peer is authorized to receive.

An empty-payload TASK_ACCEPTED is supported only with bilateral opt-in.
Absent that message, acceptance is unknown. TASK_REJECTED, TASK_FAILED,
TASK_CANCEL, TASK_STATUS, CONTEXT_REQUEST and CONTEXT_RESPONSE are reserved
for future negotiation. Do not silently downgrade. Never reply to an ACK
or ERROR with another ACK or ERROR.

### Context

Require a nonblank contextId and positive integer version. Changed content
under an existing identity requires a higher version. Hosts that maintain
context history enforce that rule. Include optional objective text,
instructions as an array of text, constraints and expectedOutput as
objects, data as JSON, and references as an array of objects with nonblank
uri strings. Additional reference descriptors count toward the limit.
Use a maximum of 65,536 bytes for the complete compact UTF-8 packet,
including names, punctuation, escaped characters and reference descriptors.
Measure after parsing with compact JSON, literal Unicode, no optional
whitespace and no optional slash escaping. The reference encoder sorts
keys and uses Python JSON number formatting. Avoid floats close to size
limits when peers use different formatting. The envelope and legacy
transport limits apply separately.

Context is supplied information. A reference cannot grant access. No
implicit retrieval or execution occurs. Keep private notes, work memory,
leases, verification and workflow policy in the application. Export only
explicitly authorized data, including nested JSON and metadata.
The profile reserves keys named `note`, `notes`, `privateNote` and
`privateNotes` recursively, including inside arrays and reference objects.
Matching ignores case, underscores and hyphens. These keys trigger
`INVALID_PAYLOAD`. The host must check other keys and free text for
sensitive information before export.

## Federation and recovery rules

1. Configure direct HTTPS peers, permitted domains, local and remote
   gateways, supported profile versions and negotiated extensions. Use
   authenticated connection facts and host policy, never trust a domain
   or address simply because it appears in JSON. No directory, public
   discovery, relay, shared database or broker is required.
2. At submission, bind a caller request ID to the authenticated sender.
   Persist the outbound envelope and retry record atomically. An identical
   caller retry returns the same item. Changed content conflicts.
3. Validate raw bytes before generic dispatch. Authenticate and authorize
   the origin and the sender, verify the local destination and preserve
   original bindings through alias changes. A mailbox endpoint must fail
   closed on bad or unsupported declarations. A peer without any common
   profile rejects at transport level. A peer that understands this profile
   may return a targeted ERROR for an unsupported operation.
4. Key inbound storage by authenticated origin domain and messageId.
   Atomically store the item, unique key and reproducible receipt.
   Release the ACK only after commit. Reuse the saved receipt on identical
   retry. A changed field anywhere, including metadata, conflicts. Do not
   use generic Message equality for deduplication.
5. Keep delivery (QUEUED, DELIVERED, FAILED), acceptance (UNKNOWN,
   ACCEPTED) and task state (OPEN, COMPLETED) independent. An authorized
   result commits once and closes the assignment on the requester side.
   A different second terminal result conflicts. On the assignee side
   atomically save the result and queue its return. A late ACK affects
   only delivery. A replacement worker uses the original persisted
   binding and parent rather than an originating client session.
6. On transient failure, reuse the complete original envelope, including
   timestamp and ID. Use bounded backoff, agree a retry window and retain
   duplicate evidence throughout it. A failed or timed-out delivery can
   leave the remote outcome uncertain. At-least-once delivery does not
   guarantee exactly-once execution of external actions.

The host supplies durable transactions and identity verification. Core
implements pure protocol checks. Do not release a receipt for a proposed
transition or treat an unverified response as proof of storage.

## Conformance resources

Use the files in `maple/core/mailbox/spec/` or the kit's `spec/` folder. The envelope and
packet schemas are self-contained JSON Schema 2020-12 documents. The
envelope schema includes the syntax for optional TASK_ACCEPTED. Only
enable this operation for explicitly configured peers. Schema validation
does not establish authentication, commit, size, duplicate suppression,
reserved private fields, integer token syntax or equality of correlated fields. Validate those
rules separately.

The original examples are independent fixtures. Reset host state before
each named scenario. They reuse task IDs. The examples deliberately omit
receipts for intermediate messages. Test the alternate ERROR as a
recognized sender's negative response, not a required reply from an
implementation that cannot decode the profile at all.

Apply each invalid vector to a fresh copy of its base. A set operation
assigns the value at the given path, remove deletes the indicated field.
A transition supplies its optional parent and negotiated extensions.
A missing state delta means leave the prior value unchanged. In particular,
do not reset completion if a receipt arrives late.

## Legacy interoperability

Import `LegacyAdapter` and `encode_local_request` from
`maple.core.mailbox.legacy`. Only the revision 3 adapter reads
and writes addresses such as `research||aroora.ai`. It does not change
the legacy server or database. Keep the strict version 1.0 peer envelope
on its existing endpoint. A native envelope is never a revision 3 body.

| Operation | Host supplies | Adapter returns |
| --- | --- | --- |
| LegacyAdapter(rows) | A trusted, transaction-local list of mapping records | Translator over that snapshot |
| to_legacy(message) | Validated native data message | Compact peer bytes with stable legacy ID |
| from_legacy(raw, origin=…, destination=…, sender=…, receiver=…) | Authenticated origin, local domain and configured gateway IDs | Native Message with stable UUID and timestamp |
| from_receipt(raw, parent, peer=…) | Authenticated responding domain and original Message | Native delivery ACK for the saved mapping |
| to_receipt(ack) | Bound delivery ACK | Revision 3 receipt bytes |
| encode_local_request(data) | Revision 3 send, reply or completion object | Compact local API request bytes |

Map mail, task, standing and result to MESSAGE, TASK_REQUEST, STANDING_TASK
and TASK_RESULT. For native export, preserve the complete packet as
legacy JSON. Legacy peers cannot be assumed to interpret native constraints.
Refuse downgrades that require peer enforcement. On first legacy import,
omit a null packet or wrap its object as version 1 data with a stable
contextId. Use saved mappings for the reverse trip. A legacy delivery
receipt must match status, recipient, ID and peer. It cannot express
acceptance.

Use the same mapping snapshot for a task, subsequent messages, receipts
and the final result, including after restart. Include all relevant parent,
result and duplicate records. Serialize competing changes. Persist the
updated JSON rows together with the corresponding application records.
On rollback discard the working copy. Never transmit bytes or acknowledge
an inbox entry before commit. These records contain message content and
must stay private. The adapter itself provides no persistent storage.

The host chooses the route. A revision 3 `/reply` body may include
`request_id`. For `/done`, omit it and send only body and optional packet.
The encoder cannot distinguish the route from those shared fields.

Apply the size limit to the whole encoded revision 3 request, including
the wrapper. Local requests allow 65,536 bytes, peer messages 131,072 and
receipt bodies 4,096. Enforce the inbound transport cap before buffering
bodies. Reject oversize messages without truncation. A full native packet
may fit a peer message and still exceed the local request limit. The
legacy name, subject, body and request ID limits also apply.

## Python integration

Install the supplied wheel in a virtual environment. No mailbox extra,
server, agent instance or new database is necessary. Import the optional
namespace explicitly. MAPLE's existing package initializer still imports
other SDK modules. This release does not split the Python distribution.

```python
from maple.core.mailbox import (
    AgentAddress, ContextPacket, ParentRef, PeerBinding,
    build_message, decode_message, encode_message, plan_delivery,
)

research = AgentAddress.parse("research#aroora.ai")
harabot = AgentAddress.parse("harabot#autonetes.ai")
packet = ContextPacket(
    "ctx-inv-4827", 1,
    data={"currency": "USD", "received": "8740.50", "expected": "4500.00"},
    constraints={"authorizePayment": False},
    references=[{"uri": "urn:invoice:4827"}],
)
task = build_message(
    "TASK_REQUEST", sender="aroora_mail", receiver="autonetes_mail",
    source=research, destination=harabot,
    payload={"subject": "Review INV-4827", "body": "Review only.",
             "packet": packet.to_dict()},
)
outbound = encode_message(task)
# Simulated, independently configured identity facts for this example.
route = PeerBinding("aroora_mail", "autonetes_mail", research, harabot)
received = decode_message(outbound)
proposal = plan_delivery(received, binding=route, authenticated_domain="aroora.ai")
assert proposal.task == "OPEN" and proposal.ack_required

# Construct the response for a transaction. Only release after commit.
ack = build_message(
    "ACK", sender="autonetes_mail", receiver="aroora_mail",
    source=harabot, destination=research,
    parent=ParentRef(research.domain, str(task.message_id)),
    payload={"status": "DELIVERED"},
)
back = PeerBinding("autonetes_mail", "aroora_mail", harabot, research)
receipt = plan_delivery(ack, binding=back, authenticated_domain="autonetes.ai",
                        parent=task)
assert receipt.delivery == "DELIVERED"
assert receipt.acceptance is None and receipt.task is None
```

Use decode_message on raw bytes before parsing with a general decoder.
Use validate_message on a complete plain object when its JSON parser has
already rejected duplicate fields. encode_message revalidates mutable
Core messages. Save the returned bytes so later application edits cannot
alter a retry. validate_response checks an immediate parent and both
directions. A MESSAGE follow-up may also continue in the original direction.
Enable acceptance with extensions=("TASK_ACCEPTED",) on both the binding
and relevant message operations only when both peers agreed.

Pass plan_delivery the immutable host-authorized binding and the domain
authenticated by the transport. Never construct these from the received
envelope. In one serialized transaction supply stored by origin and ID,
parent by origin and referenced ID, and terminal by assignment, if present.
An exact stored retry can be recognized without a parent. For duplicates,
apply no state changes and reuse the previously saved receipt where
ack_required is true. A new ack_required decision calls for an ACK after
commit. A nonrecoverable ERROR proposes FAILED for an unconfirmed delivery
only. A recoverable ERROR makes no state change. Never downgrade an already
confirmed delivery. A None field always means leave the stored value alone.

MailboxError is a ValueError with a stable code. Treat invalid addresses,
packets, too-large bodies, unsupported versions and malformed correlations
as input failures. Reject unauthorized senders and nonlocal destinations.
REPLAY_CONFLICT, DUPLICATE_CONFLICT and RESULT_CONFLICT require investigation,
not a new ID to bypass the conflict. The host should avoid returning private
details. No API authenticates an arbitrary address string.
