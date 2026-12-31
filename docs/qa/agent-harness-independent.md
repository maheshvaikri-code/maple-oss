# Independent G5 QA for Agent Harness

**QA Engineer · 2026-12-30 · 1621dd59..490ddc19 · Darwin · Python 3.12.16**

**Focused QA passed.** No material defect reproduced in these checks. This report covers the disposable synthetic host and Studio. Full regression, isolated PostgreSQL lanes and security sign-off are separate. Recheck any subsequent behavioral changes before promotion.

## Executed acceptance checks

| Phase | Exercise | Observation |
| --- | --- | --- |
| 81 | Synthetic host with all three goals, plus existing harness tests | Native turns completed and registry stayed unchanged. Two existing database tests require opt-in. |
| 82 | Compact two entries containing ASCII and a four-byte character at 5, 6 and 7 bytes | Whole suffix retained, including the separator in the cost. |
| 83–84 | Denied predicates, malformed output, unexpected factory error, preflight fallback, uncertain outcome and insufficient reserve | Engine tests passed. A synthetic unknown goal went to held. Debug log search found neither the synthetic canary nor the valid goal. Journal contents remain readable to authorized operators. |
| 85 | Fixed counter operation, unknown operation, traversal-like label and scratch payloads of 4095, 4096 and 4097 bytes | Count matched up to 4096. Larger input and invalid operations rejected. |
| 86–87 | Concurrent transitions, stale step, reopen after first step and child process exit after claim | Single transition won. Restart retained the first frame. The interrupted claim retained 128 tokens and refused both revision attempts. |
| 88–89 | Approve, deny, stale decision, self-review, cross-tenant step, replay and branch | Terminal decisions held. Parent replay stayed unchanged and branch started with no frames, reviewer or spend. |
| 90 | Chrome driver and inspection of 13 captures | Both palettes at 360, 1280 and 1440 CSS pixels and CSS zoom 200%. Sign-in, empty, lost response, stale and branch views inspected. Actions and status remained readable. Keyboard submit, retry, stepping, modal Escape and focus restoration exercised under reduced motion. |
| 91 | HTTP origin, malformed body, role, tenant, reused code, expiry and logout | Unauthorized requests failed. Expiry also invalidated an already obtained dispatcher. |
| 92 | Eight threads, one synthetic host, one private SQLite file, 48 distinct keys, alternating approvals and denials | All 48 receipts matched replay, each with two frames and 72 tokens. Reopening recovered 48 records. Timing is one local measurement. |

## Reproduction and output excerpts

Run from the repository root with the existing virtual environment and pinned Playwright.

```sh
export PATH="$PWD/.venv/bin:$PATH" PYTHONPATH="$PWD:$PWD/apps/maple-web"
python -m tools.design_references
MAPLE_AGENT_SHOTS="$(mktemp -d)" python apps/maple-web/agent_lab.py --check
python -m pytest -q tests/agent_harness apps/maple-web/tests/test_agent_lab.py --disable-warnings
python -m pytest --no-cov -q tests/harness tests/agent_harness apps/maple-web/tests/test_agent_lab.py
python -m pytest --no-cov -q -rs tests/harness
```

```text
26 design references verified
Studio passed: sign-in, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
============================== 96 passed in 3.97s ==============================
======================== 179 passed, 2 skipped in 0.68s ========================
SKIPPED [1] tests/harness/test_drill.py:45: set MAPLE_TEST_HARNESS_DRILL=1 with private PostgreSQL 17 tools
SKIPPED [1] tests/harness/test_receipt.py:102: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
======================== 83 passed, 2 skipped in 0.14s =========================
```

The independent Python probe timed submit, two steps at revisions 0 and 2, decision at 4 and replay for Review billing. It checked the reopened history and SQLite integrity after timing. It also submitted UTF-8 goals at 1023, 1024 and 1025 bytes and checked the scratch and memory boundaries above.

```text
sessions=48 workers=8 frames=96 elapsed=0.226s integrity=ok
goal and scratch byte boundaries passed
memory bytes 5,6,7: [('🌱', 1), ('a\n🌱', 0), ('a\n🌱', 0)]
```

The first focused run passed without interventions. Pytest emitted a deprecation warning about the unset asyncio fixture loop scope. No assistive technology or physical mobile device was exercised. The Chrome test simulates stale, refresh failure and expired responses. The Python tests independently exercise server-side stale and expiry behavior.

## G5 recheck at eef2c8d5 including b8eb8875

**Focused QA passed after the disclosure fix.** The initial checks at 490ddc19 missed a material gap. A runner could read frame text before approval. This recheck supersedes that verdict for phases 88–90.

Ran the same design verification and Chrome command, inspected the 13 fresh captures, then ran both pytest selections above with `--no-cov`. Chrome explicitly asserted two withheld messages for the runner, readable invoice evidence for the reviewer and matching runner replay after approval. The new host regression also covered redelivery of a denied branch.

An independent loopback HTTP probe submitted Review billing twice with distinct UUIDv4 keys. For each run it inspected raw JSON from step, list and duplicate submit after each turn. Only the reviewer received invoice text during review. After approval, list and duplicate submit returned the reviewed frames to the runner. After denial both continued to withhold output. An initial malformed request key returned HTTP 400 as expected by the UUID contract. The same two PostgreSQL opt-ins remain outside this focused run.

```text
26 design references verified
Studio passed: sign-in, lost reply, stale, retry, two steps, review, replay, branch, session cleanup, theme and viewport matrix
============================== 97 passed in 0.61s ==============================
======================== 180 passed, 2 skipped in 0.76s ========================
HTTP runner step, list and resubmit verified, decision=True
HTTP runner step, list and resubmit verified, decision=False
```
