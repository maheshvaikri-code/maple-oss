"""Exercise the same published vectors as external implementations."""

from __future__ import annotations

import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from maple.core import mailbox as mb
from maple.core.message import Message

SPEC = Path(mb.__file__).parent / "spec"


def read(name: str) -> dict[str, Any]:
    value = json.loads((SPEC / name).read_bytes())
    assert isinstance(value, dict)
    return value


VECTORS = read("vectors.json")
EXAMPLES = read("examples.json")["examples"]


def test_structured_address_vectors() -> None:
    for case in VECTORS["addresses"]:
        address = mb.AgentAddress.parse(case["input"])
        assert str(address) == case["display"]
        assert address.url_component() == case["url"]
        assert address.to_dict() == case["wire"]
    for value in VECTORS["invalidAddresses"]:
        with pytest.raises(mb.MailboxError):
            mb.AgentAddress.parse(value)


@pytest.mark.parametrize("case", VECTORS["invalid"])
def test_invalid_wire(case: dict[str, Any]) -> None:
    value = deepcopy(EXAMPLES[case["base"]])
    path = case.get("set", case.get("remove"))
    if path:
        obj = value
        for key in path[:-1]:
            obj = obj[key]
        if "remove" in case:
            del obj[path[-1]]
        else:
            obj[path[-1]] = case["value"]
    with pytest.raises(mb.MailboxError) as failure:
        mb.decode_message(json.dumps(value))
    assert failure.value.code == case["error"]


@pytest.mark.parametrize("case", VECTORS["transitions"])
def test_wire_and_decisions(case: dict[str, Any]) -> None:
    ext = tuple(case.get("extensions", ()))
    item = EXAMPLES[case["item"]]
    msg = mb.decode_message(json.dumps(item), extensions=ext)
    raw = mb.encode_message(msg, extensions=ext)
    assert json.dumps(json.loads(raw), sort_keys=True) == json.dumps(
        item, sort_keys=True
    )
    parent = mb.validate_message(EXAMPLES[case["parent"]]) if "parent" in case else None
    research = mb.AgentAddress("research", "aroora.ai")
    hara = mb.AgentAddress("harabot", "autonetes.ai")
    if item["header"]["sender"] == "aroora_mail":
        route = mb.PeerBinding("aroora_mail", "autonetes_mail", research, hara, ext)
    else:
        route = mb.PeerBinding("autonetes_mail", "aroora_mail", hara, research, ext)
    delta = mb.plan_delivery(
        msg, binding=route, authenticated_domain=route.remote.domain, parent=parent
    )
    assert delta == mb.DeliveryDecision(
        False,
        case["ackRequired"],
        case.get("delivery"),
        case.get("acceptance"),
        case.get("task"),
    )


def test_invoice_and_schema_contract() -> None:
    schema = read("envelope.schema.json")
    packet = read("packet.schema.json")
    assert schema["$defs"]["packet"] == {
        k: v for k, v in packet.items() if k not in ("$schema", "title")
    }
    assert VECTORS["profile"] == mb.PROFILE == read("examples.json")["profile"]
    assert set(
        schema["properties"]["header"]["properties"]["messageType"]["enum"]
    ) == mb.REQUIRED_KINDS | {"TASK_ACCEPTED"}
    task = EXAMPLES["task"]["payload"]["packet"]
    amounts = task["data"]
    result = EXAMPLES["result"]["payload"]["packet"]["data"]
    assert task["constraints"]["authorizePayment"] is False
    assert (
        result["difference"]
        == str(Decimal(amounts["received"]) - Decimal(amounts["expected"]))
        == "4240.50"
    )
    assert result["currency"] == amounts["currency"] == "USD"


def test_profile_is_opt_in() -> None:
    plain = Message.ack()
    assert Message.from_json(plain.to_json()).to_dict() == plain.to_dict()
    with pytest.raises(mb.MailboxError):
        mb.decode_message(plain.to_json())
