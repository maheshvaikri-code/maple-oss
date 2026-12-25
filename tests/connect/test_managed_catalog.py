"""Check the management boundary against every shipped factory without network."""

from http.client import HTTPSConnection
from pathlib import Path
from typing import Dict
from unittest.mock import Mock, patch

from test_business_gateway import CASES as BUSINESS
from test_data_gateway import CASES as DATA
from test_devops_gateway import CASES as DEVOPS
from test_phase2 import CASES as MESSAGING
from test_phase2 import MAIL
from test_workplace_gateway import CASES as WORKPLACE

from maple import connect
from maple.connect.data import _SQL


def test_every_binding(tmp_path: Path) -> None:
    operations = {op.name: op for op in connect.local_operations(tmp_path)}
    args: Dict[str, Dict[str, str]] = {name: {"id": "7"} for name in operations}
    for name, recipient, *_ in MESSAGING:
        fixed = []
        if recipient == MAIL:
            fixed = ["sender@example.org", "Digest"]
        if name == "whatsapp":
            fixed = ["1234567", "v23.0"]
        op = getattr(connect, name)(*fixed, [recipient])
        operations[op.name] = op
        args[op.name] = {"recipient": recipient, "text": "fixture"}
    db = Mock()
    for provider in _SQL:
        op = connect.data_reader(provider, {"chosen": ("schema", "table")}, connect=db)
        operations[op.name] = op
    operations["s3.read"] = connect.data_reader(
        "s3", {"chosen": ("sample-bucket", "us-east-1", "doc")}
    )
    for catalog, reader, cases in [
        (connect.business_inventory, connect.business_reader, BUSINESS),
        (connect.data_inventory, connect.data_reader, DATA),
        (connect.workplace_inventory, connect.workplace_reader, WORKPLACE),
        (connect.developer_inventory, connect.developer, DEVOPS),
    ]:
        for row in catalog():
            name = row["operation"]
            provider = name.split(".")[0]
            if provider in cases:
                parts, _raw = cases[provider]
                operations[name] = reader(
                    provider,
                    {"chosen": parts},
                    host=None if row["host"] else "lab.example",
                )
    resolve = Mock()
    approve = Mock(return_value=False)
    m = connect.ConnectorManager(
        "lab", audit=lambda *_: None, resolve=resolve, approve=approve
    )
    assert sorted(operations) == [r["operation"] for r in connect.connector_inventory()]
    for name, op in operations.items():
        values = args.setdefault(name, {"resource": "chosen"})
        m.install(
            op,
            {"agent": {field: [v] for field, v in values.items() if field != "text"}},
        )
    registry = m.registry("agent")
    assert len(m.search("agent")) == 195
    with patch.object(HTTPSConnection, "connect") as dial:
        for name, op in operations.items():
            if op.approval:
                assert registry.execute(name, args[name]).is_err()
        assert approve.call_count == 192
        dial.assert_not_called()
        resolve.assert_not_called()
        db.assert_not_called()
    rows = m.report()["operations"]
    assert len(rows) == 195
    assert all(
        r["compatibility"] == "compatible" and r["health"]["condition"] == "unknown"
        for r in rows
    )
