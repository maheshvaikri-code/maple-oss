# Resume an ordered stream after a receiver interruption

The private `maple.communication._resume` adapter stores one authorized
sender, receiver, workspace and stream per local SQLite file. The receiver
operator provisions the path and route, bounds the number of files, and
owns recovery. Use a private directory and synthetic, non-sensitive data.
The file holds plaintext text chunks and opaque trace IDs. Keep the same
file through restarts and never reuse stream IDs for a new generation.

## Delivery contract

Delivery to the consumer is **at least once** after durable ingest. A producer
numbers chunks from 1 and keeps each original message until the receiver
confirms ingest. Broker publication alone gives no such confirmation.
Missing chunks block later writes. Retry the missing prefix in order.
An identical retained retry is harmless. Changed text or trace IDs conflict,
and retries outside the retained window fail. Resolve conflicts or expired
retries against producer records before proceeding.

One consumer per route processes the oldest pending chunk and acknowledges
only after its effect commits. Use the full route and sequence as a sink
idempotency key. A crash before acknowledgement repeats that chunk with
a fresh span linked to the original producer. Concurrent acknowledgements
cannot advance twice. Concurrent workers may repeat the same effect.

## Use and limits

Provision `Route("alpha", "beta", "west", "orders")` on both peers.
Send `route.message(1, "one", producer_span).with_link("work")` over
[secure NATS](secure-nats.md). Authorize that route at the receiver before
calling `inbox.ingest(link.sender, message)`. Use the verified transport
link for identity and local policy for workspace access. Never choose a
file or authorized route from the incoming message. A new write returns
`True` and a matching retry returns `False`. Both indicate committed data.

Open `Inbox(path, route, window=256)` with the same configuration on every
restart. `inbox.cursor()` reports the last contiguous acknowledgement,
initially zero. `inbox.pending(recorder)` returns `None` or a chunk and
open consumer span. Finish the span with the outcome of each attempt.
Call `inbox.ack(chunk)` on success only. The return value distinguishes
a new acknowledgement from a retained duplicate.

- Use opaque ASCII letters, digits, underscores and hyphens for route names
  (1–128 characters, subject to tighter transport limits).
- Each file retains the latest 1–4096 chunks according to its configured
  window, including acknowledged chunks. Text is limited to 16 KiB UTF-8
  per chunk. At the maximum, allow 64 MiB of payload plus SQLite overhead
  and journal space. There is no time-based erasure or secure purge.
- A full pending window raises `BufferError`. Pause production until
  acknowledgements free space. Invalid frames, scopes or ordering raise
  `ValueError`. Propagate SQLite faults without confirming progress.
  SQLite serializes writers with a five-second busy timeout. Offload
  blocking work from a busy event loop.
- On file loss or uncertain storage, stop and reconcile against the producer.
  A new path creates an empty inbox. To roll back the adapter, stop its
  callers and preserve the file for reconciliation. Existing MAPLE streams
  and stores are unchanged.

Run `python -m pytest -o addopts='' tests/monitoring/test_resume.py` with
the NATS extra and a local handshake-first `nats-server` to exercise the
two-peer disconnect, replay and reply over mutually authenticated TLS.
