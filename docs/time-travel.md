# MAPLE Time Travel

For registered Python workflows, model substitution, sanitized imports and reversible archival, see [Workflow Time Travel](workflow-time-travel.md). This page covers the procurement debugger.

Investigate how an earlier decision affected a result. In the procurement exercise you can replay the original supplier selection, try a faster selection agent and compare price, delivery and simulated model usage. Each alternative has its own ID and parent. Nothing can place an order.

This is a private preview for a fixed synthetic workflow. It does not rewind production databases or import arbitrary Graph, Workspace, Observe or provider histories. The [existing recovery paths](durable-runtime.md) remain responsible for interrupted work and unknown effects.

## Open the Studio debugger

Use a private terminal and an unprivileged account on macOS or Linux. From the repository root use Python 3.11 or newer and PostgreSQL 17 with initdb, pg_ctl and postgres on PATH.

~~~sh
python -m pip install -e '.[durable,security]'
python -m tests.time_travel_lab
~~~

Open the printed loopback URL in a browser on the same machine. Enter the key from the same launch. Keep the terminal private, never put the key in the URL and never forward the port. The key grants access to this temporary tenant only. Signing out clears the tab. The launcher key remains usable until you stop the listener.

1. Inspect the original request. It has a $1,200 budget and a seven-day delivery window. The value agent selects Alder for $900 with delivery in six days.
2. Select **Offers** and replay the checkpoint. The three recorded offers come from history. No worker or model runs.
3. Create a branch at Offers with the speed agent. It should select Birch for $1,100 with delivery in three days. The first two checkpoints remain identical.
4. Compare the branch with its parent. The decision costs $200 more and saves three days. The original review never authorizes the branch.
5. At **Selection**, change only the model to detailed. The supplier remains the same. The simulated draft uses 40 additional output tokens.
6. Reopen the original to verify that its draft and review remain intact. To try a case with no eligible supplier, set a $500 budget after Offers. Missing price and delivery deltas remain unknown.

The timeline stores four boundaries. The selected checkpoint itself is retained. Edits affect the next step.

| Index | Checkpoint | Stored evidence | Permitted changes after it |
|---|---|---|---|
| 0 | Request | Budget and deadline | Budget, days, agent, model |
| 1 | Offers | Recorded supplier quotes | Budget, days, agent, model |
| 2 | Selection | Chosen offer or no match | Model |
| 3 | Draft | Recorded wording and token counts | Replay only |

~~~mermaid
flowchart LR
    R[Request] --> O[Offers]
    O --> V[Value selects Alder]
    V --> D[Original draft]
    O --> S[Speed selects Birch]
    S --> B[Branch needs review]
    S --> M[Detailed draft needs review]
~~~

## How it works

~~~mermaid
sequenceDiagram
    participant W as Durable workers
    participant P as Private PostgreSQL
    participant T as Time Travel
    participant S as Management Studio
    participant G as Offline Graph
    W->>P: Commit task results and transitions
    Note over W,P: Separate synthetic reviewer permits draft
    T->>P: Verify completed source and index checkpoints
    S->>T: Replay run and index
    T->>P: Read verified evidence
    T-->>S: Stored state
    S->>T: Fork parent with digest, edits and request ID
    T->>P: Check tenant, revision, capacity and retries
    T->>G: Execute remaining fixed steps
    G-->>T: Synthetic outputs
    T->>P: Append child and lineage atomically
    T-->>S: Compare parent and child using Observe
~~~

The original traverses MAPLE Durable with separate worker processes. A second synthetic database identity supplies the fixture approval before drafting. This exercises the role boundary and does not signify a real purchasing decision. The debugger has no approve or send command. Branches run through a local MAPLE Workflow with closed operations. A fork is independent of the original worker leases. A failed branch transaction leaves the parent unchanged.

Every record carries a revision digest. The journal verifies its bounded history, including retained prefixes and parent digests. This detects inconsistent evidence under the trusted local owner assumption. It does not defend against a database administrator who can rewrite all records. Both PostgreSQL and the launcher account are trusted. No tenant credential can be supplied in request JSON to switch scopes.

## Python API

Use `maple.timetravel.TimeTravel` explicitly. The following example uses the checkout's disposable cluster and synthetic fixture helper. Studio is optional.

~~~python
from uuid import uuid4
from maple.timetravel import TimeTravel
from tests.time_travel_lab import cluster, seed

with cluster() as db:
    original = seed(db, "red")
    travel = TimeTravel(db, "red")
    offers = travel.replay(original["id"], 1)
    assert len(offers["state"]["offers"]) == 3
    key = str(uuid4())
    child = travel.fork(
        original["id"], original["digest"], 1, {"agent": "speed"}, key
    )
    report = travel.compare(original["id"], child["id"])
    assert report["delta"]["days"] == -3
    assert report["delta"]["price"] == 200
    assert child["review"] == "required"
    assert travel.history()[0] == original
~~~

| Operation | Contract |
|---|---|
| `TimeTravel(db, tenant)` | Trusted lab owner on a private Unix socket in maple_time_travel. Tenant is red or blue. Python callers are trusted hosts and must bind the tenant themselves. |
| `install()` | Initialize the separate journal schema. Repeatable. |
| `capture(run_id)` | Verify a completed native fixture and capture it once. An exact repeat returns the original. Caller-supplied outputs are excluded. |
| `history()` | Return detached records in commit order, with at most one original and 32 children or descendants per tenant. |
| `replay(run_id, index)` | Return one stored frame with stage and cumulative state. Never executes the recorded step. |
| `fork(run_id, digest, index, changes, request_id)` | Verify the exact parent revision and append the simulated suffix. Use a unique lowercase canonical UUID per intent. An identical retry returns the saved branch. |
| `compare(left_id, right_id)` | Compare a parent with a direct child or a record with itself. Signed deltas are candidate minus baseline. |

Budget is an integer dollar amount from 100 through 10,000. Days is an integer from 1 through 30. Agent choices are `value` and `speed`. Model choices are `brief` and `detailed`. They are deterministic simulators. Supply at least one effective change. No callable, URL, free-form prompt, external model or approval override is accepted. For nested forks check the selected frame before editing. Earlier checkpoints can carry different limits from the parent's final settings.

Observe uses simulated rates of 1,000 nanoUSD per input token and 2,000 per output token. The original brief draft has 60 input and 20 output tokens. The detailed variant has 60 input and 60 output tokens. Total usage describes the represented draft. New usage counts only the branch's simulated generation. Reopening a comparison does not run or bill a model. Eligibility checks price and delivery constraints only.

## Troubleshooting and rollback

Invalid settings or boundary indices raise ValueError. A missing run raises LookupError. A stale digest, conflicting request, invalid journal or full tenant raises RuntimeError. Storage failures can raise DurableError. After losing a reply, read history and retry the same request ID with exactly the same intent. Never treat an unconfirmed commit as permission to make a different submission.

Studio rejects malformed requests, origin or key mismatches, stale references and unavailable storage. Keep the key in memory. An unavailable or corrupt journal requires inspection. Do not disable the guard or modify rows. Start a fresh lab if you reach the branch limit.

Press Enter in the launcher to close Studio and dispose of the temporary PostgreSQL cluster. The index survives investigator restarts against the same database. It does not survive disposal of the lab. Existing Core schemas, earlier Studio profiles and the unpublished browser SDK 1.0.0 remain available without this profile. See [ADR 265](adr/265-time-travel.md) for the trust boundary.
