# Correlating agents and collecting evaluation results

Use one trusted collector and one local SQLite file per evaluation campaign.
Each authenticated producer owns one ordered stream starting at sequence 1.
Keep the database in a private directory on local storage. Never allow a
message to choose the path, producer identity or roster. The operator owns
the database, its backups and retention until results are reconciled.
Do not reset a producer sequence or reuse a file for a different campaign.

The roster contains 1–1,024 distinct ASCII producer names of 1–128
letters, digits, underscores, dots, colons or hyphens. Keep a fixed window
of 1–4,096 outcomes per producer, default 256. The cursor accepts positive
signed 64-bit sequence numbers. Invalid input raises ValueError. SQLite
errors propagate. Do not acknowledge a failed commit.

## Trace propagation

Start a new local span for each hop. Export only two opaque identifiers in
`metadata.mapleTrace`. The current trace continues on the receiver and
the remote parent appears as a span attribute. SpanRecorder checks local
parents against local history, so use a remote link across processes.
Both IDs must be 32 lowercase hexadecimal digits. Invalid context
raises ValueError before recording. Check the returned Result for recorder
errors such as sampling. Trace IDs do not grant access. Only propagate trace context between peers
that share a tracing policy.

```python
from maple.autonomy.observability import SpanRecorder
from maple.core.message import Message
from maple.monitoring.distributed import trace_metadata, start_remote_span

client = SpanRecorder()
worker = SpanRecorder()
span = client.start_span("submit").unwrap()
message = Message("TASK", sender="alpha", receiver="beta",
                  metadata=trace_metadata(span))
received = Message.from_json(message.to_json())
remote = start_remote_span(worker, "execute", received.metadata).unwrap()
assert remote.trace_id == span.trace_id
assert remote.attributes["remote_span_id"] == span.span_id
worker.finish_span(remote.span_id).unwrap()
client.finish_span(span.span_id).unwrap()
```

For secure transport, attach the configured link before sending. Verify
delivery through the channel before invoking start_remote_span. The example
uses a serialization round trip and makes no network connection.

## Resume an interrupted result stream

```python
from pathlib import Path
from tempfile import TemporaryDirectory
from maple.autonomy.evaluation import EvalResult
from maple.monitoring.distributed import EvaluationLedger, evaluation_frame

with TemporaryDirectory() as directory:
    path = Path(directory) / "campaign.sqlite"
    roster = ("alpha", "beta")
    collector = EvaluationLedger(path, roster)
    packet = evaluation_frame(1, EvalResult("case1", True, 1.0))
    assert collector.record("alpha", packet)
    restored = EvaluationLedger(path, roster)
    assert restored.cursor("alpha") == 1
    assert not restored.record("alpha", packet)
    assert restored.record("beta", evaluation_frame(1, EvalResult("case2", False, 0)))
    assert restored.summary() == {"total": 2, "passed": 1, "failed": 1}
```

The producer must keep the same frame until the collector acknowledges
commit. The host transports the frame, authenticates the sender and maps
the stream to a campaign. Use separate non-overlapping case assignments
for workers. The unit of accounting is one producer and sequence number.
Only pass/fail is reported. The same outcome at the same sequence is
indistinguishable across cases. Outputs, names, prompts and judge
rationales stay with the producer. Validate assignments separately.

Record returns true after committing a new outcome and false for a matching
retained replay. A gap requires resending from the last committed cursor.
A conflicting outcome or an expired replay requires investigation. Never
advance a cursor to bypass either error. Store the summary and cursor
together with the replay window in a single SQLite transaction. Use one
collector host, even when several producers are on different machines.
The ledger does not retain token streams or implement a hosted dashboard.
