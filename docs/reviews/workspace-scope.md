# Phase 46 · Project Reviewer · G6 entry

**G6 entry approved for the private local preview at `47f1023e`.** The evidence and reviews were committed and the tree was clean at sign-off. This decision grants no merge, release or publication approval.

The [full Python regression](../qa/workspace.md#full-python-regression) recorded 7,003 passes, seven skips and five passing subtests. A second environment covered five of the skips with 51 tests passing. The two remaining cases concern security enforcement that the tested transports do not claim to provide.

I compared `30d59e23..47f1023e` with the [brief](../briefs/workspace.md), [plan](../plans/workspace.md) and [ADR 259](../adr/259-workspace.md). The evidence below comes from the recorded runs. I checked the diff and confirmed that only documentation changed after the independent recheck at `e9653e62`. `git diff --check 30d59e23..47f1023e` emitted no diagnostics.

| Brief | Evidence and limits |
| --- | --- |
| 1. Private start and separate roles | [Independent QA](../qa/workspace-independent.md) exercised two Chrome contexts, denied access and sign-out. [Security](../qa/workspace-security.md) verified loopback binding, role checks and bounded memory. Both keys are visible to the launcher operator. |
| 2. Sourced reply or miss | The adapter uses MAPLE's InMemoryLexicalRetriever. [Local verification](../qa/workspace.md) records the HttpAgent 1.0.9 assistant reply. Independent QA verified decoded deltas against state, browser citations and a Neptune miss. The stream carries text. The browser obtains the citation from state. |
| 3. Review the exact revision | Independent QA covered wrong-role, stale and racing decisions, rejection and revision, and one approval request followed by receipt recovery. [G4](workspace.md) closed the lost competing edit with a regression test and browser recheck. No open major or blocking findings. |
| 4. Failure handling, access and documentation | QA exercised unavailable state, truncated streams, keyboard input, both themes, reduced motion and widths down to 360 CSS pixels. The [guide](../workspace.md) documents the protocol subset, tab-local edits and shutdown. The [native Chrome zoom check](../qa/workspace.md#native-zoom-follow-up) confirmed that sign-in, draft and pending review fit without horizontal scrolling at 200% zoom in a 1280 × 900 window. |

The README, Unreleased changelog, walkthrough, screenshot and application checks cover the preview. The plan records the optional protocol version amendment. The diff adds no dependency, public SDK surface, durable storage, delivery action or deployment. Static checks and 65 focused tests are recorded in local verification. Hosted dependency auditing remains outstanding before release.
