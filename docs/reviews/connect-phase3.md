# Engineering metadata readers · independent gates

[Decision](../adr/205-connect-devops.md) · [Test record](../qa/connect-phase3.md)

G4 identified that the earlier guide conflated authorization refusal and an approved unknown alias. 0973955 covers the public failure code and recorded event across all 25 providers. Security identified an unbounded integer token conversion on earlier Python versions and unrealistic platform counts. 8e9001c rejects oversized integers before conversion, limits Kubernetes replicas to nonnegative signed 32-bit values and bounds Docker and Grafana counts to nonnegative signed 64-bit values.

Independent code, security and QA reviewers passed the corrected local scope. The security reviewer reported zero targeted secret matches and no dependency changes. Independent QA checked limits at 1 MiB and ran 11 integer checks each for Docker, Grafana and Kubernetes.

The CISO and Head of Data co-signed the synthetic scope only. The existing journal and retention policy apply. No new persisted data. Reassess before live use or by 2027-01-25. No online dependency vulnerability audit was run. Production release and live provider verification remain separate gates.
