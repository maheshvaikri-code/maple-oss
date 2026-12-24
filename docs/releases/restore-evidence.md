# Restore evidence · local evaluation kit

Project Reviewer approves R1–R4 for local evaluation against the
[brief](../briefs/restore-evidence.md). The [QA report](../qa/restore-evidence.md)
records scoped snapshots, rejected references, matching and divergent
cold copies, the CLI correction, clean installs and regression results.
[Operator guide](../restore-evidence.md).

Release Manager verified both added modules byte for byte against b4d0131
in the wheel, source distribution and source archive. The temporary build
uses 2.3.0.dev0+gb4d0131 to distinguish this additive preview. The source
archive excludes the separate working README edit. The kit includes the
license, seven guides and SHA256SUMS. No tag, publication or deployment.

```text
4647ff128a4ed74406b5282f05cbe6fa4612e3f221ff954beb06e94352f2bb36  dist/MAPLE-recovery-b4d0131.zip
No errors detected in compressed data of dist/MAPLE-recovery-b4d0131.zip.
```

To withdraw the tool, stop invoking it and retain the references, cutover
records and matching build. There is no schema migration to undo. Keep
workers fenced pending manual reconciliation. Independent receipts,
cross-host fencing, identity rotation, durable external audit and retention
controls still require separate qualification.
