# ADR-178 · Independent recovery inputs

Use additive opt-in Python modules. Preserve ADR-177 as a separate check.
Client and identity owners supply complete evidence for a named cutover.
A trusted operator records a SHA-256 pin separately for each immutable
batch. The audit owner independently observes privileged and denied actions,
seals sequence and terminal digest outside the database and checks archives
against those records. A pinned partial feed can still omit events.
The database, audit store and policy authority require separate custody.

CISO design review requires bounded inputs, no credential or record logging,
positive fencing evidence and refusal on errors. Head of Data requires
minimal identifiers, restricted access, holds overriding expiry and no purge.
Risk Officer retains E1–E9 without exceptions. Review with independent
security and QA before handoff. A local simulation cannot certify independent
failure domains. Test only private temporary clusters. Role replacement uses
distinct principals to avoid name reuse.
