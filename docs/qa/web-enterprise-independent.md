# Web Fleet independent QA · 30 December 2026

[ROLE: QA Engineer] · G5 · 5824368a..fbd82f84 · Class L · Enterprise and startup profiles enabled.

**Verdict for fbd82f84 — return to G3.** Lost decision receipts can block the reviewer for the rest of the session. Verify recovery on the corrected candidate before sign-off. The full qualification run, engine and screenshot matrix, extension checks and security verdict belong to the separate integration and security reports. No external service used.

## Local regression evidence

The targeted run used disposable PostgreSQL on the local lab path. Pytest warned that asyncio_default_fixture_loop_scope is unset. The working tree is shared and other reviewers added tests during the review. These results describe the initial run only.

```text
$ python -m pytest -o addopts= -q apps/maple-web/tests/test_fleet*.py
.........................                                                [100%]
25 passed in 6.97s
$ python -m tools.design_references
26 design references verified
$ cd apps/maple-web
$ node --version
v24.24.0
$ node --test tests/fleet-sdk.test.mjs tests/releases.test.mjs
✔ fleet confines the bearer to same-origin calls and clears it on logout (9.249459ms)
✔ invalid responses and revocation fail closed without echoing secrets (0.261792ms)
✔ install, upgrade and reversible rollback retain immutable loopback snapshots (627.647083ms)
✔ reject missing, replaced or duplicate pin, unsigned assets, links and changes (652.252584ms)
✔ an invalid current release cannot serve but a verified rollback can recover (578.161459ms)
✔ refuse writer contention, unsafe metadata and signed release substitution (411.328958ms)
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2296.570042
```

| Scope | Executed checks | Result |
|---|---|---|
| 67 and fleet administration | Access and gateway tests including origin, one-use assertion, role, revocation, quota, tenant isolation and stale dispatch | Passed |
| 68–71, 75 | Run tests including duplicate intent, concurrent claims, recovery, uncertain dispatch, budget and revision, decision and branch isolation | Passed |
| 72–73, 79 | Synthetic workflows, Connect and Observe tests plus independent input boundary checks | Passed |
| 74, 76–78 | SDK tests and independent Chrome fault injection | SDK tests passed. Browser recovery failed |
| 80 | Local release tests above | Passed |
| 66 | Full CI and qualification launcher | Outside this targeted run |

For each skill I called the registry validator with units −1, 0, 1, 2, 19, 20, 21, true, 1.0 and 10¹⁰⁰. Only integers from 1 through 20 were accepted before cost enforcement. Empty, fullwidth and 65,537-character topic strings were rejected.

```text
support 13 boundaries passed
escalation 13 boundaries passed
```

## Browser findings

I used the repository Playwright with Chrome, routing every request in memory to the real Studio files, built SDK and synthetic API responses. No server was needed. These probes assess browser recovery independently of server persistence.

1. **High · reviewer recovery.** Supply two interrupted runs. Approve the first. Record the decision and mark the run complete in the fixture, then abort the decision response. Refresh and open the second run. Deny it. The previous review buttons have disappeared, and Studio blocks the next decision before sending it. Retain a way to replay the original request with its original key, or reconcile confirmed decisions against the exact prior actor, run, digest and answer. Add a browser regression proving a subsequent independent review works.
2. **Low · session reset.** After inspecting a run, sign out and sign in again. The hint in the empty detail pane stays hidden.
3. **Recovery risk · accepted submission.** Respond successfully to submit and abort the following snapshot. The status loses the accepted run ID. Clicking Queue run again generates a distinct key. Show the accepted ID and direct the runner to retry only the refresh. The probe simulated two clicks and did not observe an automatic retry.

```text
Outcome unknown. Refresh the history before retrying the same action.
review available after refresh: false
second decision: A previous action is unconfirmed. Retry that action before changing inputs. requests total: 1
hint visible after sign-in: false
```

```text
Could not load current data. Refresh to try again.
Could not load current data. Refresh to try again.
different submission keys 2
```

## Reverification · 6fe55a54

**Targeted QA verdict — pass.** All three findings above were resolved. The working tree differed from this commit in the reviewed files only by line wrapping of a Python test declaration. Full qualification and the browser matrix are separate gates.

Using the same Chrome and in-memory API harness, I refreshed after losing the first approval response, clicked Retry after the approval controls disappeared and denied the second run. The replay sent the original body including the same key. The third request reached the independent second run. Signing out and back in restored the hint. In a separate runner session, the receipt survived a failed history call and Refresh recovered without submitting twice. An operator probe checked the new audit target and revision. The repository trial in `tests/fleet.mjs` now exercises both lost acknowledgements against the lab.

```text
Outcome unknown. Refresh the history before retrying the same action.
review available after refresh: false
same decision and key: true
second decision: Confirmed request for run second. Refresh to check progress. 7:38:14 PM requests total: 3
hint visible after sign-in: true
Confirmed request for run first. History unavailable. Refresh without resubmitting.
History updated. 7:38:14 PM
different submission keys 1
pause · worker-1 · v1

$ python -m pytest -o addopts= -q apps/maple-web/tests/test_fleet*.py
..........................                                               [100%]
26 passed in 6.87s
$ cd apps/maple-web
$ node --test tests/fleet-sdk.test.mjs tests/releases.test.mjs
ℹ tests 6
ℹ suites 0
ℹ pass 6
ℹ fail 0
ℹ cancelled 0
ℹ skipped 0
ℹ todo 0
ℹ duration_ms 2375.202209
```
