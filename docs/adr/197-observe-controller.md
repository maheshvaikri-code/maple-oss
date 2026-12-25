# 197 · Signed collection and read-only tenant console
Extend ADR 190 and 196 within their existing trust boundary. Use offline signed files from independent producers, central operator import into one private Core Ledger per tenant and a separate read-only loopback console. Use the existing gateway guards, one random expiring bearer per tenant allocated by the trusted host, no tenant selector or remote access. No public SDK, protocol change or service dependency.

G1 governance
- CISO. Keep producer keys out of the browser. Trust the operator signing a reviewed download. A signature attests the submitting operator, not the accuracy of a browser measurement. No unsigned imports. Reject aliases, cross-tenant reads and unbounded queries. Local trusted POSIX paths only.
- Head of Data. Retain ledger records under Core's explicit operator backup, cutoff and replay floor rules. Never auto-delete. Keep console results in page memory only. Scorecards compare adjacent equal UTC windows. Redacted trace metadata only.
- Head of AI. Count only measured tokens and explicitly supplied rates. Missing coverage is visible. Separate workflow from worker grades and abstentions. No guessed model cost or remote judge.
