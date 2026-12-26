# Phase 9 review record

[Brief](../briefs/connect-phase9.md) · [ADR 211](../adr/211-connect-operations.md) · [Evidence](../qa/connect-phase9.md)

The CISO and Head of Data co-signed the private synthetic design only. No security exception granted. Compliance approved the synthetic scope. The local operator owns disposal of trial data, replicas and sidecars at trial end or within 24 hours. Review before live deployment or by 2027-01-25.

G4 returned the first candidate for a major audit ambiguity. Worker regions named admin.pause or admin.resume could imitate control events. Two regression cases failed in each affected module before the change. Commits 29e1ba9 and 0a26811 reserve the labels and ee45c1e switches administration to the dedicated internal sink. The console integration test caught the intermediate mismatch. Lost acknowledgment and cross-issuer tests now cover both boundaries. Independent code review passed 8fe2fa9. No unresolved blockers.

G5 QA independently checked identity lifetime limits, the Connect suite and PostgreSQL evidence. Security reviewed the runtime, secret scan, cached advisory audit, fixes and local demo. Security and compliance passed 8fe2fa9 for private synthetic use only. The fixture gives every local client the selected role. Never expose it to other hosts. Only documentation changed between 8fe2fa9 and dd0dbbe.
