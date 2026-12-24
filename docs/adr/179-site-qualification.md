# ADR-179 · Separate execution and observation

Use existing verified database connections and a dedicated synthetic
workspace. Keep command steps independent across hosts. The host owner
runs each step, the observer controls receipt custody and the release
digest. No remote command execution or credential forwarding is built in.

CISO design constraints require strict local file access and verified TLS
over TCP. A host report is advisory. Bind each report to a fresh exercise
and a known artifact. Distinct observed machine identifiers cannot prove
independent failure domains. Head of Data limits archives to validated
opaque audit events, separate pins and explicit hold evidence. The
custodian supplies protected local storage, independent anchors and
monitoring. A writable filesystem cannot guarantee immutability against
its administrator. Risk Officer retains E1–E9 pending site verification.
