"""Validate Chrome's actual messages and Observe export with this Core checkout."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from maple.core.mailbox import decode_message, validate_response
from maple.observe import Event, Ledger, summarize

data = json.load(sys.stdin)
run = data["run"]
assert [check["role"] for check in run["checks"]] == ["cost", "delivery", "policy"]
for check in run["checks"]:
    task = decode_message(json.dumps(check["task"]))
    result = decode_message(json.dumps(check["result"]))
    validate_response(result, task)
    assert task.payload["packet"]["contextId"] == run["id"]
    assert result.payload["packet"]["data"] == check["passed"]

events = [Event.from_dict(row) for row in data["events"]]
assert len(events) == 4
assert all(event.tenant == "local" for event in events)
assert all(event.producer == "maple-web" for event in events)
assert len({event.trace_id for event in events}) == 1
assert len({event.event_id for event in events}) == 4
assert sum(event.kind == "workflow" for event in events) == 1
assert sum(event.kind == "agent" for event in events) == 3
assert "PrivateSupplier" not in json.dumps(data["events"])
with TemporaryDirectory() as folder:
    ledger = Ledger(Path(folder) / "trial.db", "local")
    assert ledger.append(events) == 4
    assert ledger.append(events) == 0
    assert summarize(ledger.read())["count"] == 4
print("Core accepted 3 task/result pairs and 4 Observe events. Replay added 0.")
