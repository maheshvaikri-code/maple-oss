# MAPLE Connect · local review

[Brief](../briefs/connect.md) · [ADR](../adr/202-connect.md) · [Evidence](../qa/connect.md)

- G4 and independent QA returned e36f023 to engineering. Reserved and non-string keys escaped through Core keyword expansion. The Connect-specific registry snapshots and validates arguments on synchronous and asynchronous paths. No Core API changed.
- Security, QA and code review found generator audit callbacks could return without persisting anything. c2505f4 enforces the declared synchronous None return. Test audit doubles now explicitly acknowledge successful writes with None. Eight new regression cases failed first. All three reviewers passed the corrections.
- Head of Data withheld the initial co-sign pending explicit ownership, retention and versioning. 7d1f194 supplies the inventory and a versioned journal. Review then reproduced a foreign application ID being overwritten on an empty database. 80fa0ef rejects it. The independent reviewer verified the file was byte-for-byte unchanged. QA checked 16 concurrent initializations and version drift. Security, QA and code review passed the revised storage.
- CISO, Head of Data and Head of AI co-signed the synthetic local boundary. No new dependency or provider. The security reviewer reported zero secret pattern matches. No online dependency audit was run. G6 scope excludes publication.
