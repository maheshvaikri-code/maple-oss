# MAPLE Agent Harness

Run a team one specialist at a time, close the client between turns and release the result only after independent review. This **local synthetic profile** exercises the native agent loop without a live model or external accounts. The separate [MAPLE Test Harness](harness.md) checks scenarios and recovery drills.

[Python](#start-with-python) · [Studio](#run-studio) · [Registration](#register-a-team) · [Recovery](#recover-a-run) · [Qualification](qa/agent-harness.md)

## Start with Python

Use a trusted POSIX machine with Python 3.12, SQLite and `/usr/bin/wc`. In a fresh virtual environment at the repository root, run `python -m pip install -e .`. The SDK is also included in the local Core wheel. Studio uses the source checkout.

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.agent_harness import AgentHarness

with TemporaryDirectory() as directory:
    path = Path(directory) / "runs.sqlite"
    host = AgentHarness.synthetic(path)
    run = host.submit("alice", "Review delivery", "request-1")
    first = host.step("alice", run["id"], run["revision"])

    # A new client resumes against the same private journal.
    host = AgentHarness.synthetic(path)
    pending = host.step("alice", first["id"], first["revision"])
    assert pending["status"] == "review"
    assert pending["frames"][0]["text"] == "Output withheld until approval."

    evidence = host.replay("robin", run["id"])
    print(evidence["frames"][0]["text"])
    host.decide("robin", run["id"], evidence["revision"], True)
    approved = host.replay("alice", run["id"])
    print(approved["status"], approved["spent"])
    child = host.branch("alice", run["id"], "request-2", goal="Review access")
    assert child["parent"] == run["id"] and child["frames"] == []
```

The first line prints the delivery policy. The second prints `completed 72`. Token counts are synthetic. The temporary directory is deleted when the example ends. To reproduce a crash, see [the process-loss test](../tests/agent_harness/test_host.py).

## Management Studio

Open the [resumable supervisor](harness-workspace.md) for versioned planning, local workers, a permission checkpoint and independent release. For a quick single-turn demonstration, use the separate team exercise below the supervisor.

In the disposable Management Studio lab, open **Build → Agent Harness** as an author. Select access, billing or delivery and choose **Run agent team**. Each exercise uses one shared work unit. Research retrieves the policy, then Review checks the handoff. The receipt shows measured duration, synthetic token usage, and whether output was withheld.

The exercise ends at the human checkpoint and its temporary journal closes. **Use goal** fills the form without spending work. The page keeps the last eight receipts it has seen. Leaving clears that list. The latest exercise remains in the lab, and recent workspace activity can supply its revision and duration. After an interrupted response, refresh and check the revision before starting another exercise.

For an independent decision or a branch, start a fresh run in the [standalone lab](#run-studio). The closed exercise cannot be promoted.

![Management Studio exercise and history](qa/studio-harness-exercise.png)

## Run Studio

Use the [Agents playground](agents.md#use-studio) to preview a pattern on separate synthetic data. Queue a run below it to exercise the team review flow.

From a private interactive terminal at the checkout root, run

```sh
PYTHONPATH="$PWD" python apps/maple-web/agent_lab.py
```

Visit the printed loopback URL in two tabs. Sign in as **alice** in one and **robin** in the other using their separate one-time codes. Do not share the terminal or log the codes. Anyone controlling the terminal can assume all lab identities. Codes expire after 15 minutes. Enter `codes` to replace unused codes. Sessions expire after 15 minutes and signing in again replaces the same identity's previous session.

1. As Alice, queue **Review billing**. Run **research** and **review** in order. Progress, route, attempts and tokens are visible. Results remain withheld.
2. As Robin, refresh and inspect the recorded frames, then confirm approval or denial. A stale revision requires a refresh. The second specialist verifies the policy handoff. Robin makes the human decision.
3. As Alice, refresh. Approval exposes the results and enables a fresh branch. Denial is terminal and leaves results withheld. Branches require another decision.
4. Sign in as **bob** or **jules** to inspect the separate blue tenant. Sign out and press Return in the terminal to stop the gateway and discard the journal.

![The reviewer checks the billing policy and handoff before making a decision](qa/agent-harness-studio.png)

## How a turn runs

```mermaid
flowchart LR
    Studio[Local Studio] --> Gateway[One-time sign-in and grants]
    Gateway --> Host[AgentHarness]
    Python[Trusted Python host] --> Host
    Host <--> DB[(Private SQLite)]
    Host --> Hooks[Policy and skill]
    Hooks --> Router[Preflight route selection]
    Router --> Agent[AutonomousAgent]
    Agent --> Fixture[Offline provider]
    Fixture --> Counter[Fixed artifact counter]
    Agent --> Output[Output check]
    Output --> DB
```

```mermaid
sequenceDiagram
    participant A as Runner
    participant H as Supervisor
    participant J as Journal
    participant R as Reviewer
    A->>H: Submit goal and key
    H->>J: Queue once
    loop One specialist per step
        A->>H: Run ID and exact revision
        H->>J: Claim and reserve tokens
        H->>H: Execute a bounded agent turn
        H->>J: Commit frame and settle usage
        H-->>A: Metadata and withheld output
    end
    R->>H: Replay frames
    H-->>R: Evidence and revision
    R->>H: Approve or deny this revision
    H->>J: Commit one decision
    A->>H: Read run
    H-->>A: Approved text or withheld result
```

## Register a team

The Python host is a trust boundary. Authenticate the user before passing a principal to any method. Never bind unverified browser claims directly to this API. The [Studio gateway](../apps/maple-web/agent_lab.py) derives the principal from a short-lived session and restricts goals to the three supplied examples.

Construct `AgentHarness(path, *, version, grants, routes, skills, team, hooks=(), context_bytes=2048, budget=256, reserve=128)` with reviewed offline implementations. See the [runnable registration](../maple/agent_harness/_lab.py) and [engine tests](../tests/agent_harness/test_engine.py).

| Setting | Contract |
| --- | --- |
| `path`, `version` | Stable owner-only directory and private regular SQLite file. Keep a new registration version and journal for each change to executable code. The configuration check compares declared values and names. It cannot detect replaced callback code. |
| `grants` | Principal to (tenant, actor, role). Roles are runner and reviewer. Use one identity per tenant and actor. Members can see tenant history, including synthetic goals. Only a reviewer can inspect unapproved output. |
| `team`, `skills` | Ordered tuple of 1–8 specialist names and a map to trusted functions taking goal and compacted history. Return up to 1,024 UTF-8 bytes of instructions. The next specialist receives prior output internally. |
| `hooks` | Tuple of predicates taking stage, specialist and text. Each must return exactly True at input, context and output. Errors fail closed. Hooks and factories run in the trusted Python process. |
| `routes` | Ordered tuple of up to eight (name, factory) pairs. Return a fresh, tool-free AutonomousAgent with empty memory, one reasoning step, no retries, reflection frequency above one and an explicit token cap within reserve. Raise RouteUnavailable only before invocation to try another route. |
| `context_bytes` | Keep whole recent frames including separators, up to 32,768 bytes. A frame exceeding the remaining limit stops inclusion of older entries. Each result is limited to 4,096 bytes. |
| `budget`, `reserve` | Per-run token ceiling and per-turn reservation. A claim requires the full reserve. On success the journal refunds the unused portion. An uncertain attempt keeps the reservation. This profile does not calculate currency charges. |

The artifact processor accepts only byte or word counts on at most 4,096 bytes. It invokes a fixed system executable with a private working directory, bounded input, minimal environment and a two-second timeout. There is no shell, browser-selected path or general-purpose command runner. This restriction does **not** isolate arbitrary Python code. Do not load untrusted plugins.

## Recover a run

- `submit(principal, goal, key)` and `branch(principal, id, key, goal=...)` deduplicate matching requests for the same tenant and actor. Reuse the original key on a lost response. A changed intent conflicts. Use ASCII letters, digits, underscores and hyphens for keys, up to 64 characters.
- `step(principal, id, revision)` claims a queued turn for the owner. Two simultaneous requests cannot both advance that revision. If the response is lost, use `replay` to inspect the current revision.
- `replay(principal, id)` reads saved evidence without calling an agent. `history(principal)` returns the latest 50 tenant submissions. Branching starts a fresh run from the goal with its own token budget and independent approval. Arbitrary checkpoint editing belongs to [Workflow Time Travel](workflow-time-travel.md).
- `decide(principal, id, revision, approved)` accepts only the current review revision and an independent reviewer. Once decided, refresh to confirm the outcome.
- A process loss after a claim can leave a run **running**. A caught execution error leaves it **held**. Neither state is reclaimable. Preserve the directory for inspection and avoid automatic retries. **Failed** indicates insufficient reserve before the next turn. The journal contains plain synthetic data and must remain private.

The profile provides local restart recovery while the journal survives. Distributed workers, production identity, remote model execution, arbitrary shell access and unattended recovery of unknown effects are outside this profile. Use [Durable](durable-runtime.md) for the separate PostgreSQL workflow runtime.

## Verify

```sh
python -m pytest -q -o addopts= tests/agent_harness
npm --prefix apps/maple-web ci --ignore-scripts
PYTHONPATH="$PWD:$PWD/apps/maple-web" python -m pytest -q -o addopts= apps/maple-web/tests/test_agent_lab.py
PYTHONPATH="$PWD" python apps/maple-web/agent_lab.py --check
```

The last command uses the checkout's Playwright and an installed Chrome. Set `MAPLE_AGENT_SHOTS` to a private directory to save the screenshots.
