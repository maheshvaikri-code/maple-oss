# 235 • Workspace operations

A separate authenticated read samples runtime, policy reporting and optional Observe storage independently. Use existing SELECT privileges and a dedicated workspace ledger pinned by an operator. The Observe event contract identifies tenants but has no workspace field. Require an explicit workspace association. Share no data between Studio processes. Never expose event payloads, DSNs or exception messages.

CISO G1 co-sign for synthetic scope. Preserve Studio's loopback boundary, recheck operator sessions and keep administration separate. Automatic actions confined to bounded read retries. No public SDK changes, new grants or remediation credentials.
Head of Data G1 co-sign for synthetic scope. Use bounded process memory for sampled incident state and a private dedicated Observe ledger. Audit retention remains independent. No new external sinks or real records.
