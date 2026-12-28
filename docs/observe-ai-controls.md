# Shared spending and paired evaluation checks

Use the [Observe guide](observe.md) for event fields, token units, storage and signing. These checks run on a trusted host. An application must call admission before dispatch and enforce its own provider limits. A passing report never approves a deployment.

## Rehearse offline

From the source checkout on POSIX with Python 3.10 or later, run the following command. It needs no account, service or API key.

~~~sh
python -m tools.observe_ai_trial
~~~

Two processes compete for the same budget. A fresh handle checks the outstanding amount before settlement. The second half scores a passing candidate and a candidate whose per-case regression would disappear in an average. A successful rehearsal includes a deliberately blocked candidate.

~~~mermaid
sequenceDiagram
    participant W as Worker
    participant B as Shared local budget
    participant P as Provider adapter
    participant O as Observe
    W->>B: Reserve maximum cost for one event
    alt First admission
        B-->>W: Committed hold
        W->>P: Dispatch once with enforced token limits
        alt Trusted usage
            P-->>W: Metered tokens
            W->>B: Settle usage against bound rates
            W->>O: Append the same priced event
        else Outcome unknown
            W->>B: Leave outstanding hold intact
        end
    else Duplicate or refusal
        W->>W: Do not dispatch
    end
~~~

## Spending boundary

The Python helpers remain private. The offline trial demonstrates integration without changing any provider adapter. Each budget file supports 100,000 reservations. Transactions check the history count and totals. Accessing an existing request also checks its stored fields and settlement against a checksum. These checks detect accidental damage. They cannot authenticate the database against a malicious writer or detect restoration of an older consistent copy. On a mismatch stop dispatch and reconcile against trusted records.

Choose a dedicated file for each tenant and accounting period on local POSIX storage with working SQLite locks. All cooperating workers must use the same file. Use an owner-only directory and stable paths. Keep the telemetry ledger in a separate file. Never replace, rotate or delete a live budget, even while restarting workers. Reopening with a different tenant, period or limit must fail.

Use one unique producer and event ID per request, bound to an opaque trace, workflow, agent and model. Estimate the maximum bill using the full input and permitted output, including reasoning and any billable retry. Rates and balances are integer nano-US dollars. A duplicate reservation does not authorize another call. On a timeout or lost acknowledgement, keep the hold. Obtain trusted usage for the original request before settling it. Fabricating a zero charge can free funds incorrectly. If a charge exceeds its reservation, retain the actual cost and stop further admissions for that period. Investigate the provider bound before starting a new accounting period.

An Observe append and a budget settlement are separate transactions. Persist the original priced receipt under host policy until both acknowledge it. Retry the same evidence after a lost response. Never rerun the provider to regenerate a receipt. There is no cross-host consensus, automatic hold expiry, billing integration or enforcement over code that bypasses admission.

## Check signed release evidence

A trusted evaluation producer supplies two [signed Observe exports](observe.md). Use a dedicated producer and its existing private 32-byte exchange key. Each file must contain exactly one model and one evaluation event for every declared case. Keep all three files owner-only (0600) under owner-only directories (0700). Each signed batch is limited to 2 MiB and 1,000 events, so a release can have at most 500 cases. Reports are authenticated metadata, without encryption. Do not include prompts, answers or real user identifiers.

Bind each event ID to a dataset version, release, case and kind before signing. Use the lowercase hex digest of the compact UTF-8 JSON array. All four values are opaque Observe identifiers. For example, the producer can construct a model event ID as follows.

~~~python
import hashlib
import json

fields = ["tickets.v1", "build.1", "login", "model"]
event_id = hashlib.sha256(json.dumps(fields, separators=(",", ":")).encode()).hexdigest()
~~~

For the paired score use kind `eval` and the same trace, tenant, agent and model. Give each case in each release a new trace. Record a priced usage event and an explicit evaluation score. Specify the expected case list, producer, tenant, releases and thresholds independently of the files. Use new release identifiers for new experiments. Reusing signed evidence with the same identifiers does not establish freshness.

~~~sh
python -m tools.observe_release_check \
  --tenant lab --producer judge --dataset tickets.v1 \
  --baseline build.1 --candidate build.2 --case login --case refund \
  --baseline-file "$lab/before" --candidate-file "$lab/after" \
  --key-file "$lab/key" --minimum-bp 9000 --maximum-drop-bp 100 \
  --maximum-cost-nusd 1000000
~~~

Exit 0 means every candidate score meets the floor, no individual drop exceeds the allowance, both runs have successful statuses and total candidate cost fits the ceiling. Exit 2 means complete evidence failed policy. Exit 1 means invalid input or unavailable verification. Both nonzero statuses block adoption. A failure to verify evidence should trigger investigation of the export or configuration. Do not lower a threshold to make incomplete data pass.

The comparison assumes the producer is trusted to label cases and report actual scores and prices. It does not measure judge calibration, dataset representativeness, provider invoice accuracy or deployment readiness. To withdraw the check, pause admissions, reconcile outstanding costs and preserve evidence under the tenant retention policy.
