# State continuity · local kit

Project Reviewer approves the [SC1–SC4 increment](../briefs/state-continuity.md)
for synthetic evaluation using the [recovery guide](../state-continuity.md).
[Verification](../qa/state-continuity.md) includes the independent checks,
installed wheel and sdist, cold restore, interrupted scan and full regression.

The kit contains the committed source at ac2585c, wheel, source distribution,
four module guides, drill instructions, license and manifest. Only the
temporary build copy uses version 2.3.0.dev0+gac2585c. The source archive
excludes the unrelated working README edit.

```text
023a01448d7e78115bcbdaaeacbc8f04930f2f65fee3ca3d59f575406200e8c9  dist/MAPLE-continuity-ac2585c.zip
No errors detected in compressed data of dist/MAPLE-continuity-ac2585c.zip.
```

If retiring the preview, pause new submissions, drain or reconcile open
requests, stop scanning and suspend affected rules. Preserve histories,
grants and the matching SDK for recovery. No down migration or purge.
No deployment, public tag, hosted CI run or full-rate soak. Independent
fencing, identity lifecycle, retention and audit evidence remain open.
