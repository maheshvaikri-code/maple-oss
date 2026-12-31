# MAPLE Harness

This is the **test harness**. To supervise synthetic specialists, persist their turns and approve the result in Studio, use the [Agent Harness](agent-harness.md).

Use Harness to answer two questions before giving an agent real tools.
Did it attempt the right actions within its limits? After a crash, can a
replacement finish without duplicating an update?

## Start offline

Install the local MAPLE wheel or run `python -m pip install -e .` in the
checkout. No model credentials, PostgreSQL or NATS are needed here.

```sh
maple harness test
maple harness run --approve
```

The first command checks deterministic scenarios, including denials. The
second approves a simulated ticket update. Try these expected failures
separately. Each exits 1 and reports where the run stopped.

```sh
maple harness run
maple harness run --approve --max-cost 1
```

The ticket takes two calls, classify and post, costing one declared unit
each. The flag approves only the simulated post. It grants no permission
on a durable workflow. The CLI does not load handlers or credentials from
a scenario file.

## Run your own tools

Use the Python API in a trusted process. This example has no external
effects. Replace the handler and the approval decision in your host.
Use non-sensitive constant tool identifiers. Reports include those names.

```python
from maple import Result
from maple.autonomy.tools import Tool
from maple.harness import HarnessCall, run_harness

def classify(subject):
    return Result.ok("account" if subject == "login" else "other")

tool = Tool(
    name="classify",
    description="Route synthetic support tickets",
    parameters={
        "type": "object",
        "properties": {"subject": {"type": "string"}},
        "required": ["subject"],
    },
    handler=classify,
)
report = run_harness(
    [HarnessCall("classify", {"subject": "login"})],
    tools=[tool],
    allowlist={"classify"},
    costs={"classify": 1},
    max_calls=1,
    max_cost=1,
    timeout_seconds=5,
    expected_tools=["classify"],
    expected_output="account",
)
assert report.passed
print(report.to_dict())
```

A call list specifies the arguments for each step. The harness evaluates
the last output and exact attempted tool order. A failed evaluation happens
after dispatch. It cannot reverse an effect. Use simulated providers for
testing. Tool arguments, outputs and exception details stay out of the
report. Your own handlers remain responsible for their logs.

Set `requires_approval=True` on protected tools. Pass an `approve` callback
that checks the proposed HarnessCall against the authorized action and
returns the boolean True to permit it. Missing approval denies the call.
Configure all limits explicitly. Set max_calls to 1 through 256 and
timeout_seconds to a finite positive duration. Each registered tool needs
an integer cost, even if that cost is zero. The largest accepted cost or
budget is 9,007,199,254,740,991 for exact JSON interchange. Each attempted
dispatch consumes its cost, including failed tool validation. Denials
consume nothing. The cost cap uses declared integer units,
independent of provider billing. The deadline is cooperative. A blocked
handler still needs its own I/O timeout. The SDK does not isolate untrusted
code or persist an execution journal.

### Reading reports

The runner copies the expected output before executing tools. Use a
copyable JSON value. The evaluator uses Python equality. For example,
the boolean True compares equal to 1. Use the tool's result schema for
strict type checks. A passing run requires both outcome_passed and
trajectory_passed. On early termination, outcome_passed is false and
trajectory_passed describes the attempts so far. In the offline suite,
a denied case counts as matched only when the reason and attempted actions
agree with its expectation.

Invalid policies raise ValueError before dispatch. Use unique public names
of 1 to 128 ASCII letters, digits or characters from `_.:-`. Supply JSON
keyword arguments within the 65,536 byte evaluation step limit. The
keywords self and cancellation are reserved. Missing or malformed calls,
unlisted tools, budget exhaustion, deadline, approval failure, tool error
and evaluation failure stop the sequence. Check reason and spent before
deciding how to proceed. There is no automatic retry.

## Exercise recovery

Use Python 3.11 or newer, the wheel with its `[durable]` extra and trusted
PostgreSQL 17 tools on PATH. Put the absolute bin directory containing
initdb, pg_ctl and postgres first. Use a location owned by your account
or root with no group or public write access. Run as an unprivileged user on a Unix host.

```sh
maple harness drill
```

The drill creates a private local cluster and uses synthetic logins for
separate roles. It terminates a child worker after a simulated ticket
service commits. The keyed service deduplicates the second call. The
opaque service must see one call and pause for reconciliation. The report
identifies the retained lab. Its database is stopped on completion.
Keep the lab private. Its synthetic data uses disk space. This exercise
does not cover a physical host failure.

## Inspect a real receipt

Use an authorized login and the [durable connection settings](durable-runtime.md).
Use a workspace of 1 to 100 ASCII letters, digits, underscores or hyphens.
Choose the workspace and lowercase UUID from your own receipt. This command reads
an existing authority. It does not start the lab or modify the run.

```sh
maple harness inspect --workspace lab "$rid"
```

Check the state, revision, tasks and suggested next action. If the provider
outcome is uncertain, independently verify it before using the authenticated
[recovery procedure](durable-runtime.md). Never repeat an opaque external
action just because its response went missing. Keep the run ID private.

Commands emit JSON on stdout. Exit 0 indicates a successful check or read.
Exit 1 indicates an unmet expectation, refusal, invalid receipt or
workspace, or operational failure. Exit 2 indicates a command usage error
or invalid budget. Diagnostic errors go to stderr.

## Troubleshooting

| Report or error | What to do |
| --- | --- |
| `approval_denied`, `tool_denied` | Review the requested action and allowlist. Do not broaden permissions automatically. |
| `call_limit`, `cost_limit`, `deadline` | Inspect attempted_tools and spent. A timed-out tool may already have changed external state. |
| `approval_error`, `tool_error` | Inspect the trusted host's callback and tool validation. Check external state before repeating work. |
| `invalid_call`, `evaluation_failed` | Check JSON arguments, expected output, and tool order. Evaluation failure can follow successful effects. |
| `DURABLE_DRIVER_MISSING`, `DURABLE_REQUIRES_PYTHON_311` | Install the durable extra on Python 3.11 or newer. |
| `DRILL_POSTGRES_REQUIRED`, `DRILL_POSTGRES_17_REQUIRED`, `DRILL_UNTRUSTED_POSTGRES` | Check the tool version, PATH, ownership and permissions. Use a trusted installation. |
| `DRILL_UNTRUSTED_TEMP`, `DRILL_TEMP_PATH_TOO_LONG` | Use a short, trusted local TMPDIR. The resolved path must fit 56 bytes. Each ancestor and the directory must be owned by root or the current user, with sticky protection wherever group or other writes are allowed. |
| `DRILL_FAILED` or a drill mismatch | The exercise did not verify recovery. Check local permissions, disk space and the private server log. Do not count it as a pass. |
| `FORBIDDEN`, `INVALID_STATUS` | Confirm the workspace, login grants and authority version. Do not infer provider success from a failed read. |

For the SDK, import `inspect_run` from `maple.harness` and call
`inspect_run(client, run_id)` with a configured DurableClient. It returns
a dictionary on success and raises DurableError on failure. The helper
reads one current stage with up to 16 tasks. It does not retrieve history.
