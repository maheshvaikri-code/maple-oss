# G4 review of local guarded execution

Code Reviewer · 2026-12-25 · `c061f92..8412478` · Enterprise and startup profiles enabled per [brief](../brief.md)

**G4 pass at 8412478.** All three findings are resolved. The [plan](../plans/guardrails-graph-workflows.md) stages 2–4 and [ADR 213](../adr/213-local-guarded-execution.md) require approval for the current action and consistent handling of waits, retries and checkpoints.

## Findings at 9ffad64

1. **[BLOCKER] Fixed in 4b774b1. A changed parent can resume an approved child with stale inputs.** In `maple/autonomy/workflow.py:1999–2050,2128–2144`, the child ID identifies the execution slot. A previously interrupted child resumes from its own snapshot without comparing the newly projected inputs. The new compiler at `maple/autonomy/graph.py:298–310` uses this path for nested graphs. Bind guarded child re-entry to the original mapped input snapshot. Hold incompatible checkpoints or obtain fresh review for the corrected operation. Test interrupted and completed child reuse. A changed payee must produce zero dispatch under the previous grant.

   Local probe with the policy from `test_invoice_guardrails.py` and nested graphs sharing integer amount and string payee inputs. Parent process wraps a child pay node that appends its state to a list. After approving the child request, I amended the parent checkpoint payee from vendor to changed with the expected version and resumed the parent. The second line shows parent status, state and actual fake receipts.

   ```text
   interrupted
   completed {'amount': 10000, 'payee': 'changed'} [{'payee': 'vendor', 'amount': 10000}]
   ```

2. **[MAJOR] Fixed in 4b774b1. A branch pause after a scheduled retry loses the interrupt.** The existing fan-out control flow at `maple/autonomy/workflow.py:1580–1595,1835–1838,1901–1907` now routes through guarded saves. The scheduling save advances the version inside the batch. The pause save still uses the pre-batch version. Carry the last checkpoint saved by this batch to the pause handler and preserve the version check against unrelated writers. Test pause, resume and retry count together.

   Local probe with a no-op boundary and start → [left, right] → join. Left uses `RetryPolicy(1)`, raises ValueError on attempt zero and WorkflowPause on retry. Other nodes return empty mappings. The error and stored status were

   ```text
   {'errorType': 'CHECKPOINT_CONFLICT', 'message': 'Checkpoint version does not match.', 'details': {'run_id': 'test', 'expected_version': 1, 'actual_version': 2}}
   running
   ```

## Scope and executed checks

Reviewed agent dispatch, approval and replay paths, typed graphs, workflow checks, local review binding, static compiler refusal, tests, guide, README and changelog. No new dependency. PostgreSQL execution remains outside this local review. `git diff --check c061f92..9ffad64` emitted no output.

```text
$ python -B -m pytest -o addopts='' -p no:cacheprovider -q -rs tests/autonomy/test_{agent_stages,graph_definition,invoice_guardrails,local_bindings,workflow_stages}.py tests/durable/test_graph.py
........................................................................ [ 58%]
................................................sss                      [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/durable/test_graph.py:105: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
SKIPPED [1] tests/durable/test_graph.py:187: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
120 passed, 3 skipped in 0.17s
```

## Reverification through 1c30d4a

**At 1c30d4a, finding 3 required a further fix.** Both original findings are resolved. The guarded child compares a persisted initial input digest before any reuse. The parallel pause carries the version saved by the current batch. I repeated the original amended-payee probe, then resumed the interrupted branch with a positive review value.

```text
interrupted
failed {'amount': 10000, 'payee': 'changed'} [] BOUNDARY_DENIED
interrupted
interrupted {'left': 1}
completed
```

I also completed a child, denied the parent checkpoint save, amended the parent payee, then allowed the parent save and recovered. The original receipt list stayed unchanged and the parent refused the stale child result.

```text
BOUNDARY_DENIED ['vendor']
failed BOUNDARY_DENIED ['vendor']
```

3. **[MAJOR] Fixed in 8412478. The first successful transition reports a second visit to checkpoint policy.** At `maple/autonomy/workflow.py:1277,1722` the proposed checkpoint already contains the current visit. Adding one again makes the count inconsistent across boundaries for the same action. A single pay node terminating immediately produced the following stage, target and visit values.

   ```text
   checkpoint.save pay 1
   node.enter pay 1
   node.exit pay 1
   state.commit pay 1
   edge.traverse pay:__end__ 1
   checkpoint.save pay 2
   ```

   With a real WorkflowGuard denying checkpoint.save on pay for visit_count ≥ 2, the first effect ran and the completed checkpoint was refused. The output gives the returned error, recorded visits and persisted status.

   ```text
   BOUNDARY_DENIED [1] running
   ```

   Keep the pre-transition visit count when saving successful updates. Test the first save after execution and a second visit in a loop.

`git diff --check c061f92..1c30d4a` emitted no output. Focused and legacy workflow tests produced

```text
$ python -B -m pytest -o addopts='' -p no:cacheprovider -q -rs tests/autonomy/test_{agent_stages,graph_definition,invoice_guardrails,local_bindings,workflow_stages,workflow}.py tests/durable/test_graph.py
........................................................................ [ 46%]
........................................................................ [ 92%]
.........sss                                                             [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/durable/test_graph.py:105: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
SKIPPED [1] tests/durable/test_graph.py:187: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
153 passed, 3 skipped in 0.27s
```

## Final verification at 8412478

**Pass for local execution.** Transition saves now count the visit already present in the proposed history. Initial saves, retries and pauses still count the upcoming visit. I reran the real WorkflowGuard policy from finding 3 with a terminal node and a loop. The first run persisted its only visit. The loop refused the second save as configured. A save guard acts after dispatch, so use node.enter to prevent the effect itself.

```text
completed [1] completed
BOUNDARY_DENIED [1, 2] running
```

`git diff --check c061f92..8412478` emitted no output. The same focused and legacy workflow command produced

```text
........................................................................ [ 45%]
........................................................................ [ 91%]
..........sss                                                            [100%]
=========================== short test summary info ============================
SKIPPED [2] tests/durable/test_graph.py:105: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
SKIPPED [1] tests/durable/test_graph.py:187: set MAPLE_TEST_POSTGRES=1 on an isolated PostgreSQL database
154 passed, 3 skipped in 0.23s
```
