# Data connectors · independent gates

[Decision](../adr/206-connect-data.md) · [Qualification](../qa/connect-phase4.md)

Independent code review passed 5a152fc. Security review requested a GCS decimal length check and approved 5c51af5 after the fix. The reviewer withdrew the resource exhaustion concern because the generic string validator already capped inputs at 512 characters. The new 19-digit cap still rejects unexpected padding. The targeted outgoing history scan reported zero matches. No new dependencies.

The CISO and Head of Data co-signed 5c51af5 for private synthetic use only. Host operators own credential scope, timeouts, access restrictions and workspace expiry under ADR 202. Reassess before live service or non-synthetic use. No security exception or public release approval.

Independent QA passed 5c51af5 after reviewing the PostgreSQL trial and installed wheel logs, comparing the installation with source, verifying the checksum and rerunning the 525 Connect tests.
