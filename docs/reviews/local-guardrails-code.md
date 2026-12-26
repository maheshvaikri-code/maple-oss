# G4 review of local guarded execution

Code Reviewer · 2026-12-25 · `c061f92..9ffad64` · Enterprise and startup profiles enabled per [brief](../brief.md)

**Return to build.** The [plan](../plans/guardrails-graph-workflows.md) stages 2–4 and [ADR 213](../adr/213-local-guarded-execution.md) require approval for the current action and consistent handling of waits, retries and checkpoints.

## Findings

1. **[BLOCKER] Open. A changed parent can resume an approved child with stale inputs.** In `maple/autonomy/workflow.py:1999–2050,2128–2144`, the child ID identifies the execution slot. A previously interrupted child resumes from its own snapshot without comparing the newly projected inputs. The new compiler at `maple/autonomy/graph.py:298–310` uses this path for nested graphs. Bind guarded child re-entry to the original mapped input snapshot. Hold incompatible checkpoints or obtain fresh review for the corrected operation. Test interrupted and completed child reuse. A changed payee must produce zero dispatch under the previous grant.

   Local probe with the policy from `test_invoice_guardrails.py` and nested graphs sharing integer amount and string payee inputs. Parent process wraps a child pay node that appends its state to a list. After approving the child request, I amended the parent checkpoint payee from vendor to changed with the expected version and resumed the parent. The second line shows parent status, state and actual fake receipts.

   ```text
   interrupted
   completed {'amount': 10000, 'payee': 'changed'} [{'payee': 'vendor', 'amount': 10000}]
   ```

2. **[MAJOR] Open. A branch pause after a scheduled retry loses the interrupt.** The existing fan-out control flow at `maple/autonomy/workflow.py:1580–1595,1835–1838,1901–1907` now routes through guarded saves. The scheduling save advances the version inside the batch. The pause save still uses the pre-batch version. Carry the last checkpoint saved by this batch to the pause handler and preserve the version check against unrelated writers. Test pause, resume and retry count together.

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
