# Inspect and close a synthetic Workspace incident

Use this exercise when a single failed request blocks the red tenant. A separate operator can close the Workspace reservation and preserve the failure for investigation. This never declares the durable task successful, supplies a model result, sends a reply or retries the request. The ordinary runtime, SSO and production installations have no operator enrollment from this exercise.

## Start a private lab

Use the [runtime prerequisites](workspace-runtime.md#try-a-review) in an unprivileged macOS or Linux account. Open a private terminal in this checkout with the same environment.

```sh
python -m tests.workspace_operations_lab --failed-router
```

This creates temporary socket-only PostgreSQL storage, two gateways and a deliberately failing pure router. After three attempts the launcher replaces it with the normal worker pool and prints a JSON object. Omit --failed-router for a clean start. This launcher runs offline.

- Keep the launch terminal open. Its owner sees every synthetic role. Never publish its output.
- The two entries in `gateways` have independent URLs and sign-in keys. Sign in as red Alice to see the pending request. A new red question is blocked. Blue can still work.
- Give the lab operator the socket path and only the matching `operators.red` or `operators.blue` key. These are separate from authors, reviewers and budget administrators. The local Unix account and database owner are trusted. This exercise does not establish independent operating-system identities.

## Inspect the exact run

In a second private terminal, enter the value of `socket` when prompted. The tool prompts separately for the operator key on each invocation. Never put a key in a shell argument. For automation, a private stdin pipe can provide one key line.

```sh
read -r socket
python -m tools.workspace_operations --socket "$socket" --tenant red list
```

The list shows up to 50 recent runs, newest first. Copy the durable incident UUID and decimal revision of the failed run. The incident UUID differs from the author-selected request ID. Enter the UUID and revision on separate lines.

```sh
read -r incident
read -r revision
python -m tools.workspace_operations --socket "$socket" --tenant red inspect "$incident"
python -m tools.workspace_operations --socket "$socket" --tenant red inspect "$incident" --mermaid
```

The JSON view includes the durable state, ordered events, stage policies and any closure receipt. The Mermaid view projects task states onto the installed three-stage definition. Attempt zero means no claim. A missing task is marked not_started. Neither view includes the question, draft, raw output, agent identity or arbitrary error text.

```mermaid
flowchart LR
    s0["router · failed · attempt 3"]
    s1["researcher · not_started · attempt 0"]
    s0 --> s1
    s2["evaluator · not_started · attempt 0"]
    s1 --> s2
```

Use [Graph Designer](graph-designer.md) separately to author a proposed workflow. Inspection cannot edit the definition or run.

## Decide whether to close

| Observed state | Safe action |
|---|---|
| queued or running | Check the worker processes. Resume the original request through the author session after any gateway lease expires. |
| succeeded | Refresh or replay the same request to read the result. No operator closure. |
| failed | Inspect the exhausted attempts. Close the reservation only when retiring the exact lab request. |
| needs_reconciliation | Preserve the uncertainty. Closure retires the Workspace request only. Never submit a replacement for an unknown effect. |
| Closed or stale revision | Read the receipt and refresh. Do not modify or erase the journal. |

For the deliberately failed router only, exercise the operator decision with the inspected values.

```sh
python -m tools.workspace_operations --socket "$socket" --tenant red close "$incident" --revision "$revision"
python -m tools.workspace_operations --socket "$socket" --tenant red inspect "$incident"
```

The receipt records the operator UUID, timestamp, prior state and revision. The durable state remains failed. An active gateway lease, stale revision, other tenant, wrong credential, missing reservation or second close cannot release work. If a command reports an unconfirmed result, inspect before doing anything else. A lost response can follow a committed closure.

Return to Alice and refresh. Ask a new, unrelated tracking question. Both gateways refuse the closed request ID with HTTP 409. The other tenant may use the same ID independently. This protects the exact submission key, without trying to infer equivalent intent from different IDs. An unresolved effect still counts against Core capacity.

## Stop and roll back

Press Enter in the launch terminal to stop the workers and gateways and discard the temporary database. Evidence lasts for that lab's lifetime. Keep required redacted reports privately before shutdown. Run the original [runtime lab](workspace-runtime.md) against fresh storage to return to the previous profile. No Core grants, public SDK version or browser controls changed.

See the [design decision](adr/264-workspace-operations.md), [routing exercise](workspace-routes.md), [quality comparison](workspace-quality.md) and [scale trial](workspace-scale.md).
