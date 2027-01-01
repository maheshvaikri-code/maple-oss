"""No external provider, no real connector credential."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from unittest.mock import create_autospec

import pytest

from maple.agents import Gateway as Models
from maple.agents import agent, simulated
from maple.autonomy.workflow import WorkflowContext
from maple.connect import Gateway, Operation
from maple.observe import Event, Ledger
from tests.studio_graph_runtime_lab import _invoice
from tools._production_bindings import Bindings


def test_bound_gateway_agent_and_observe(tmp_path: Path) -> None:
    item = _invoice()
    models = Models({"route": lambda: simulated(lambda text: "match")})
    assessor = agent("assessor", model="route", gateway=models, tenant="northstar")
    path = tmp_path / "events.db"
    if os.name == "posix":
        ledger = Ledger(path, "northstar")
    else:
        with pytest.raises(ValueError, match="requires POSIX private storage"):
            Ledger(path, "northstar")
        assert not list(tmp_path.iterdir())
        # Still exercise the bindings, emitted events and redaction in memory.
        recorded: list[Event] = []
        sink = create_autospec(Ledger, instance=True)
        sink.tenant = "northstar"
        sink.append.side_effect = recorded.extend
        sink.read.return_value = recorded
        ledger = sink
    bindings = Bindings(item, "northstar", "invoice-lab-v1", ledger)
    context = WorkflowContext(
        {"amount": 20}, "private-run", "release", execution_key="stable-key"
    )
    handler = bindings.agent("release", assessor, "amount", "receipt")
    assert handler(context) == {"receipt": "match"}
    with pytest.raises(ValueError):
        bindings.agent("prepare", assessor, "amount", "receipt")
    calls = []

    def record(args: dict[str, str], secret: str | None) -> str:
        calls.append(args)
        return "private-result"

    operation = Operation(
        "ledger.post",
        "Record invoice",
        ("amount", "request_id"),
        record,
    )
    gateway = Gateway(
        [operation],
        [("northstar", "sales", "ledger.post")],
        audit=lambda *record: None,
        approve=lambda *args: True,
    )
    submit = bindings.connector(
        "release",
        gateway,
        "sales",
        "ledger.post",
        {"amount": "amount"},
        "receipt",
        key_field="request_id",
    )
    assert submit(context) == {"receipt": "private-result"}
    key = hashlib.sha256(
        json.dumps(["northstar", item.workspace, "stable-key"]).encode()
    ).hexdigest()
    assert calls == [{"amount": "20", "request_id": key}]
    with pytest.raises(ValueError):
        submit(WorkflowContext({"amount": 20}, "private-run", "release"))
    assert len(calls) == 1
    with pytest.raises(ValueError):
        bindings.connector(
            "release",
            gateway,
            "other",
            "ledger.post",
            {"amount": "amount"},
            "receipt",
            key_field="request_id",
        )
    events = ledger.read()
    assert {"agent", "tool"} <= {event.kind for event in events}
    payload = json.dumps([event.to_dict() for event in events])
    for value in ("private-result", "stable-key", "private-run", "match"):
        assert value not in payload
    with pytest.raises(ValueError):
        Bindings(item, "northstar", "another-build", ledger)
    with pytest.raises(ValueError):
        Bindings(item, "other", "invoice-lab-v1", ledger)
