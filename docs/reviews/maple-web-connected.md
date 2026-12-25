# Connected pilot review

24 December 2026 · [Brief](../briefs/maple-web-connected.md) · [Decision](../adr/192-web-connected.md) · [Evidence](../qa/maple-web-connected.md)

G4 passed after the fresh reviewer checked the cancellation regression. The test holds a response, cancels the wait and verifies the next answer is rendered literally. Two minor findings were addressed. The approval record now states the exact extension exception, and the widget validates canonical UUIDv4 receipts, known states and winner consistency.

G5 static security review passed for the exact local URL. The reviewer identified a port reuse ambiguity. The extension now also rejects a gateway marker before inspecting any offer text. Connected pages omit the snapshot. A negative test on the same URL with the marker timed out waiting for refusal before the fix and passes with the guard.

Independent QA passed the nonprivileged checks at 1a7efec. The integration run separately covered PostgreSQL, real model inference and Observe replay. Scope is a trusted single-operator pilot with synthetic inputs. No production, cross-host identity or untrusted origin approval.
