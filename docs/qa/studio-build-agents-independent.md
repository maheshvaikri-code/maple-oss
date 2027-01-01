# Independent G5 QA for Build → Agents

QA Engineer · 2026-12-31 · f7ea4216..563130ea · local Chrome and unified lab

**QA pass for the tested page.** Security sign-off is separate. No blocking defects observed.

## Acceptance evidence

1. Sidebar entry, draft editing, failed and successful evaluation, staging preview, verification and rollback to an empty slot passed. The preview showed the evaluated topic despite editing the next topic. Registry text stayed unchanged.
2. The suite recovered from an initial 503, kept edits on conflict, required a reload after a lost reply and offered reviewers inspection without builder controls. An additional Playwright probe used a modified read response on refresh to simulate exhausted work units and disabled staging. Run test was disabled and the staging warning appeared.
3. Inspected 24 viewport captures across initial, review and staged states in both themes at 1280, 1440, 390 and 1280 with 200% CSS zoom. The layout reflowed without document overflow. Reduced motion was enabled. Keyboard activation moved focus into the editor and Cancel returned focus to Edit draft. Filtering by Atlas retained its lease and assignment details.

## Observed output

```text
$ python -m tools.design_references
26 design references verified
$ node apps/maple-web/tests/studio-build-agents.mjs
Agents passed · draft, failed and passing evaluation, stage, verify, revert, conflict, lost reply, reviewer, registry and reflow
```

Additional in-memory Playwright probe using the suite's local login. Name columns show requested length, resulting length and native validity. Topic columns show submitted UTF-8 bytes and HTTP status.

```text
editor focus true
name 0 [ 0, false ]
name 1 [ 1, false ]
name 63 [ 63, true ]
name 64 [ 64, true ]
name 65 [ 64, true ]
cancel focus Edit draft
filtered Registered agents

4 active leases · 3 expired · First 100 registrations by ID. Assignments reflect up to 50 recent runs.

Atlas
1 recent run
Active
supplier-screening@1
Inspect agent
Assigned runs
topic 127 200
Test completed. Evaluate this run before starting another.
topic 128 200
Test completed. Evaluate this run before starting another.
topic 129 400
Check the fields and prerequisites. Test topics allow 128 UTF-8 bytes.
quota true 1
```

Scope limits include native browser zoom, VoiceOver, rollback to an occupied slot and the full repository regression suite. These were outside this independent run.
