# ADR-174 · Optional mailbox protocol

Accepted for local development, December 23. Supersedes presentation and
address assumptions in the [plan](../plans/mailbox-profile.md). The second
handoff is authoritative. Use # only in native display, || only in the
revision 3 adapter, and structured address objects for native wire data.
Use the original name grammar and multi-label domain limits.

Build isolated Python modules under maple.core.mailbox and ship JSON
schemas and vectors as package data. Depend on Core only. Do not alter
Message, generic deserialization, AgentID, legacy applications or runtime
initialization. A profile boundary explicitly selects strict decoding.
Compare complete normalized envelopes instead of using Message equality.
Enforce packet bytes separately from transport bytes.

G1 security and data constraints · the CISO boundary is trusted host
authentication supplied as facts, explicit peers, authorized origin,
local routing, and no execution or fetching. The Head of Data boundary
keeps application stores, private notes and legacy ID persistence with
the host. Core can check a supplied snapshot and propose a transition.
Only a host transaction can make delivery durable. No implicit downgrade.
