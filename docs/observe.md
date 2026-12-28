# MAPLE Observe · operator guide

Use Observe to answer three questions about a release. Did the workflow finish correctly? What changed in latency and quality? Can we account for every reported model token? This development build runs on a trusted local POSIX host. It starts no listener and sends no telemetry by default.

For a read-only tenant console and signed browser imports, see [MAPLE Observe Enterprise](../apps/maple-web/ENTERPRISE.md).

## Install and try a synthetic tenant

From the Observe checkout, use Python 3.10+ for the combined Core and Bot demo. Use a new directory owned by your account.

```sh
python -m pip install . ./apps/maple-bot
umask 077
mkdir -m 700 observe-lab
db=observe-lab/demo.db
maple-observe --db "$db" --tenant demo demo
maple-observe --db "$db" --tenant demo report --format html > observe-lab/dashboard.html
maple-observe --db "$db" --tenant demo report --format prometheus
```

Open the HTML locally. The sample is synthetic. Keep it separate from live measurements. Regenerate reports to see updates. No script, account, browser extension or network access is required.

See [shared spending and paired evaluations](observe-ai-controls.md) to check concurrent reservations and signed evidence for individual cases.

## Cost, quality and incident decisions

A model event represents one reported usage record. Prompt includes cached input. Completion includes reasoning output. A rate card specifies four integer nano-US-dollar prices **per token**, in standard input, standard output, cached input and reasoning order. Multiply an exact dollar price per million tokens by 1,000 to obtain these units. Provide a new ID whenever a price or accounting policy changes. Record a zero rate only for a confirmed free category. Ingest trusted, normalized counts. Do not add a run total to separate calls from the same run. Keep different model versions under distinct IDs.

For internal chargeback, reconcile the model, rate ID, included subsets, reporting window and coverage with the provider statement. Discounts, taxes, separate tool fees and provider-specific billing tiers require their own reconciliation. An incomplete charge must stay unknown. A subtotal covers priced observations only. Use the same tenant, event kind and sample definition when comparing periods. A latency across all kinds combines different kinds of work. Select a kind for a service objective. Scores describe observed evaluations, not a guarantee of factual correctness.

## Trust and data handling

- Establish a separate OS account or protected directory per tenant. The tenant argument checks routing. Anyone who can read the file can access its contents. Restrict shell history, backups, signed bundles, reports and redirected output as sensitive data.
- Use opaque identifiers for agents, tools, models, workflows, traces and producers. Syntax checks cannot detect secrets inside valid identifiers. Never use email addresses, prompts, account numbers, user document names or customer text. Do not store personal data in this preview.
- Keep the database on a local filesystem with locking. Require stable trusted parent directories. Never open a database supplied by another party. Use signed event exchange for cross-host work. Use an authenticated encrypted channel or protected removable media to move files. Signatures authenticate bytes but provide no confidentiality.
- Trust each producer only for its configured tenant. Use a separate random key per tenant and producer, distribute outside the repository and rotate on staff or host changes. Stop accepting the old key after draining verified batches. The operator must authorize the mapping. A valid signature cannot prove the accuracy of a producer's prices or measurements.
- Reconcile producer health and received counts independently. A silent or disconnected producer cannot report its own absence. Check expected sample volume before interpreting a green gate.
- Define a retention period before collecting operational data. Include exports, backups, terminal logs and copies on worker hosts. Enforce host disk quotas and encryption separately. Removing rows does not securely erase filesystem pages or backups.

## Read and act

With the same db and shell variables as above, these checks can run from a local scheduler or CI after each batch. All times are UTC Unix milliseconds. Windows include start and exclude end. Select the same population for current and baseline. Use the baseline option to compare with the immediately preceding window of equal length.

```sh
maple-observe --db "$db" --tenant demo report --kind model
maple-observe --db "$db" --tenant demo trace demo-1
maple-observe --db "$db" --tenant demo check --kind eval --min-quality-bp 9000 --min-count 2
maple-observe --db "$db" --tenant demo check --kind model --max-cost-nusd 1000000000
```

The check command exits 0 when its configured conditions pass, 1 when a gate fires and 2 on bad input or storage failure. Route exit 1 to your existing release gate or on-call system. Investigate exit 2 as a collection failure. Never translate missing observations into zero traffic or zero spend. Feed Prometheus text to a host-controlled collector and keep access private. These are window snapshots. Do not add overlapping snapshots.

Quality is the floor of mean basis points over scored observations. Error rate uses explicit error status rounded up in basis points, with denied, cancelled and missed outcomes counted separately. Use 10,000 basis points for 100%. The minimum count applies to the selected events and separately to the relevant scored, timed or model sample for each enabled gate. Quality comparisons also require enough scored baseline events. Latency percentiles use nearest rank over timed observations. Review coverage before interpreting any average. A successful model record can represent an entire agent run when using the terminal adapter. Cost per success includes failed attempts in the numerator. To compare individual models, instrument at one consistent granularity across all producers.

## Restore and retain

```sh
maple-observe --db "$db" --tenant demo backup observe-lab/snapshot.db
maple-observe --db observe-lab/snapshot.db --tenant demo report --kind model
maple-observe --db "$db" --tenant demo prune --before-ms 1
```

Prune previews the count. Only add `--confirm` after operator approval and checking a private backup. Confirmation advances a durable minimum accepted timestamp even when the preview found no rows. Events older than that cutoff can no longer be ingested. Keep producer IDs stable and never recycle event identities. After restoring a snapshot, isolate it, reapply the latest approved cutoff and replay retained signed batches before switching readers. Restore does not automatically reconcile newer writes. An existing zero-byte file is treated as a failed restore. Preserve it for investigation and restore into a fresh location. Roll back the integration by disabling optional collection. Existing databases stay in place.

## Exchange between hosts

A controller accepts one producer and tenant per signed batch. Provision a separate 32-byte random binary key per pair using your secret manager. Store the local copy as a regular single-link file owned by the operator, mode 0600 in a private directory. Supply its path only. Never store a key alongside a bundle sent to another party.

```sh
maple-observe --db "$db" --tenant demo export observe-lab/batch.obs --producer example --key-file "$key_path"
maple-observe --db observe-lab/controller.db --tenant demo ingest observe-lab/batch.obs --producer example --key-file "$key_path"
```

The sender signs at most 1,000 records and 2 MiB per file. Split larger exports by timestamp range. If one producer exceeds the batch limit in a single millisecond, take one Ledger.read snapshot, filter it by producer and use sign on slices of at most 1,000 events. Transfer files via an approved channel. Keep them for recovery until the controller has accepted the batch and taken a backup. Reimporting the exact batch adds zero records. Reusing a producer and event ID with different metadata rejects the entire transaction. Never modify timestamps to get around a retention rejection. If two hosts collect the same observations, designate one authoritative producer to avoid double charging.

## Capacity and reliability

- The first open sets the database row ceiling, at most 100,000. Use the SDK for a smaller ceiling. Report windows support up to 1,000 groups per dimension. Choose stable low-cardinality IDs. Do not put trace IDs in metric labels.
- Single-host SQLite transactions serialize writes. On contention, preserve the original event identity and retry the same batch with bounded backoff. A rejected batch contributes no partial events. At capacity, review retention and start a fresh database only with a planned reporting boundary. Do not silently discard records.
- Tenant binding prevents accidental mixing of ledgers. A trusted operator who controls a signing key can assert arbitrary measurements. These are operational records, not tamper-proof financial evidence.
- Track missing data, cost coverage, rejection counts, disk use and expected producer volume alongside your service objectives. Authentication failures warrant investigating the sender and rotation state before retrying. Treat failed restoration drills as a reason to suspend retention.

## Instrument Core

Use an existing EventStream on the agent you manage. The following snippet creates a local subscriber and injects a synthetic terminal event. In a real host, attach the stream with `agent.set_event_stream(stream)` and let the agent emit events. Replace the example rates and IDs.

```python
from pathlib import Path
from maple.autonomy.events import EventStream
from maple.observe.adapters import AgentObserver
from maple.observe.contract import RateCard
from maple.observe.ledger import Ledger

ledger = Ledger(Path("observe-lab/agent.db"), "demo")
stream = EventStream()
rates = RateCard("example-v1", 1000, 3000, 1000, 3000)
observer = AgentObserver(ledger, "worker1", model="example-v1", rates=rates)
stream.subscribe(observer).unwrap()
stream.publish("run.completed", {
    "agent_id": "helper",
    "usage": {"prompt_tokens": 20, "completion_tokens": 5, "total_tokens": 25},
}, run_id="trial1").unwrap()
assert observer.failures == 0
```

Use unique, opaque run IDs. Replaying the original events is safe. Publishing a new event under an old run ID with a different timestamp is a conflict. A synchronous subscriber can add storage latency. Check observer.failures as Core isolates subscriber errors. Subscribe once per stream. Tool names are hashed for grouping. Hashing does not anonymize predictable names.

- Terminal observations carry per-run totals. Core uses zero when a count is absent, so the adapter treats zero input or output as unknown. Positive totals can still omit calls from providers that failed to report usage. Do not use those totals as an invoice. Use one model and equal regular/subset prices for a run-level estimate. For differentiated prices, record individual model events with explicit counts via `maple.observe.contract.usage` instead of using the run projection.
- `eval_event` accepts a Core EvalResult. Use kind retrieval for a retrieval fixture. Report only normalized scores from 0 to 1. The adapter drops responses, trajectories and rationales. Store a distinct event ID per case execution.
- `workflow_event` compares ordered completed nodes, terminal status, optional state subset and retry cap on a WorkflowRun. Only retry counts available on that snapshot are included. Its status reflects execution. Its score reflects expectation agreement. An expected failure can meet expectations.
- Aggregate by score meaning. A successful call or search hit measures execution, not answer quality. Evaluate against a versioned golden set separately and check the eval population. Pin fixture versions, model IDs and scoring policies before comparing releases.

## Compare releases

Try this deliberately failing synthetic regression. Six previous scores average 98%. The next six average 85%. A threshold of 500 basis points allows a five percentage point drop.

```sh
maple-observe --db "$db" --tenant demo check --kind eval --start-ms 2000 --end-ms 3000 --baseline --max-quality-drop-bp 500 --min-count 6
```

Expect `quality_drop` and exit 1. Add `--format html` and redirect stdout to keep an alert snapshot. Use `report` with the same options to view alerts without failing the command. Scripted checks run once per invocation. Configure an external scheduler for periodic evaluation. Use the [Bot integration guide](../apps/maple-bot/README.md) for opt-in local hit and miss observations.

## Evaluate Bot with the Core harness

Use the one-shot check after every fixture run. This example has one exact-answer case and one deliberate abstention. Use a fresh trace for each execution and preserve the same event IDs if retrying an interrupted upload. The local evaluator sees answers. Observe receives only metadata.

```python
from pathlib import Path
from time import time_ns
from uuid import uuid4
from maple_bot.engine import Bot
from maple.autonomy.evaluation import EvalCase, EvaluationHarness
from maple.observe import Ledger, eval_event

bot = Bot.load([])
cases = [
    EvalCase("returns", "returns policy", expected_output=(
        "[demo.md:1-1]\nReturns policy: You can return unused items within 30 days."
    )),
    EvalCase("abstain", "international shipping", expected_output=None),
]
results = EvaluationHarness().run(cases, bot.ask).unwrap()
ledger = Ledger(Path("observe-lab/eval.db"), "demo")
trace = uuid4().hex
rows = [
    eval_event(result, tenant="demo", producer="fixtures-v1", agent="bot",
               event_id=f"{trace}.{result.case_id}", trace_id=trace,
               timestamp_ms=time_ns() // 1_000_000, kind="retrieval")
    for result in results.results
]
assert ledger.append(rows) == len(cases)
```

```sh
maple-observe --db observe-lab/eval.db --tenant demo check --kind retrieval --min-count 2 --min-quality-bp 10000 --max-error-bp 0
```

Use a dedicated database or an explicit time window for each CI run. A historical aggregate can otherwise hide a recent regression. A miss in operational Bot telemetry can be a correct abstention in an evaluation. The two signals answer different questions.
