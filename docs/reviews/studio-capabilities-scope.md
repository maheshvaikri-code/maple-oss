# Studio scope review for local integration

**Project Reviewer · Pass for local integration** of `00bf9f0..bcd9106`. The [brief](../briefs/studio-capabilities.md) and [plan](../plans/studio-capabilities.md) are covered, including the additional website exclusion and Studio theme requests. This decision covers the committed range only. The unrelated working tree README and assets are excluded. Protected merge, promotion and publication remain outside this decision.

| Acceptance criterion | Evidence |
| --- | --- |
| Inventory and priorities | Counted 33 core, 32 application and 33 operator rows in the [linked inventories](../studio-capabilities.md). Priorities count each row once by its first action. Persistent pools also lists a P0 safeguard for a future write operation. |
| Session-aware discovery | The guide distinguishes 30 navigation entries from 98 inventory rows. [Independent QA](../qa/studio-capabilities-independent.md) exercised search, access filters, empty states and directory isolation. The captured views explicitly distinguish configuration from availability. |
| Live snapshot investigation | The [Playwright scenarios](../../apps/maple-web/tests/studio-capabilities.mjs) check Atlas assignments, filtered detail, counts, refresh, keyboard selection after reordering and filter clearing. [G4](studio-capabilities.md) closed the focus findings. |
| Permissions and failure handling | [Security](../qa/studio-capabilities-security.md) approved the corrected identity handling at 1b3cdaa. [Local verification](../qa/studio-capabilities.md) records browser runs for the final source, including session expiry, directory roles, stale data and retry. Only gate documentation changed afterwards. |
| Studio theme | Inspected [light](../qa/studio-capabilities-light.png) and [dark](../qa/studio-capabilities-dark.png) Playwright captures. Both show the requested red-orange accents, off-white or charcoal canvas and header toggle. QA also covers sign-in, narrow layouts and zoom. |
| Website exclusion | No tracked website paths remain. The only previously tracked file matches its original blob on disk. The local HTML, ZIP and image files remain present. |

Independent local checks returned the following output.

```text
$ git ls-tree -r 00bf9f0 website
100644 blob caff7d3bcb0929f8e752a9060b1bb9334929d2c3	website/README.md
$ git hash-object website/README.md
caff7d3bcb0929f8e752a9060b1bb9334929d2c3
$ git check-ignore -v website/README.md
.gitignore:175:website/	website/README.md
$ git ls-files website
$ git diff --check 00bf9f0..HEAD
$ .venv/bin/python -m tools.design_references
26 design references verified
```

The README, changelog, [release notes](../releases/studio-capabilities.md) and [retrospective](../retro/2026-12-27-studio-capabilities.md) are filed. The Python suite evidence predates the final browser-only fix. This review relied on the recorded test runs and makes no clean-tree or release certification.
