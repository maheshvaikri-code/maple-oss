"""Direct delivery against host-supplied authenticated and committed facts."""

import json
from dataclasses import replace
from pathlib import Path
from typing import Any, Dict, Optional

import pytest

from maple.core.mailbox.federation import DeliveryDecision, PeerBinding, plan_delivery
from maple.core.mailbox.profile import validate_message
from maple.core.mailbox.types import AgentAddress, MailboxError
from maple.core.message import Message
from maple.core.types import MessageID

SOURCE = AgentAddress.parse("research#aroora.ai")
DEST = AgentAddress.parse("harabot#autonetes.ai")
INBOUND = PeerBinding("aroora_mail", "autonetes_mail", SOURCE, DEST)
RETURN = PeerBinding("autonetes_mail", "aroora_mail", DEST, SOURCE)
EXT = ("TASK_ACCEPTED",)
SPEC = Path(__file__).resolve().parents[2] / "maple/core/mailbox/spec/examples.json"
EXAMPLES = json.loads(SPEC.read_text(encoding="utf-8"))["examples"]


def example(name: str) -> Message:
    return validate_message(EXAMPLES[name], extensions=EXT)


def receive(
    msg: Message,
    binding: PeerBinding = RETURN,
    parent: Optional[Message] = None,
    **facts: Message,
) -> DeliveryDecision:
    return plan_delivery(
        msg,
        binding=binding,
        authenticated_domain=binding.remote.domain.upper(),
        parent=parent,
        **facts,
    )


@pytest.mark.parametrize(
    "changes,code",
    [
        ({"remote_gateway": "gateway\n"}, "INVALID_BINDING"),
        ({"local": "harabot#autonetes.ai"}, "INVALID_BINDING"),
        ({"extensions": "TASK_ACCEPTED"}, "UNSUPPORTED_OPERATION"),
        ({"extensions": list(EXT)}, "UNSUPPORTED_OPERATION"),
        ({"extensions": (None,)}, "UNSUPPORTED_OPERATION"),
        ({"extensions": ("TASK_FAILED",)}, "UNSUPPORTED_OPERATION"),
    ],
)
def test_invalid_configuration_fails_closed(changes: Dict[str, Any], code: str) -> None:
    with pytest.raises(MailboxError, match=code):
        replace(INBOUND, **changes)


def test_authentication_and_both_endpoints_checked_even_on_retry() -> None:
    msg = example("task")
    with pytest.raises(MailboxError, match="INVALID_ADDRESS"):
        plan_delivery(msg, binding=INBOUND, authenticated_domain="")
    with pytest.raises(MailboxError, match="UNAUTHORIZED_ORIGIN"):
        plan_delivery(msg, binding=INBOUND, authenticated_domain="other.ai", stored=msg)
    for binding in [
        replace(INBOUND, remote_gateway="other"),
        replace(INBOUND, remote=AgentAddress("other", SOURCE.domain)),
    ]:
        with pytest.raises(MailboxError, match="UNAUTHORIZED_SENDER"):
            receive(msg, binding, stored=msg)
    for binding in [
        replace(INBOUND, local_gateway="other"),
        replace(INBOUND, local=AgentAddress(DEST.name, "third.ai")),
        replace(INBOUND, local=AgentAddress("other", DEST.domain)),
    ]:
        with pytest.raises(MailboxError, match="NONLOCAL_DESTINATION"):
            receive(msg, binding, stored=msg)


def test_replay_checks_complete_envelope_with_json_types() -> None:
    saved = example("task")
    saved.metadata["trace"] = {"ok": True, "items": [1, 2]}
    retry = example("task")
    retry.metadata["trace"] = {"items": [1, 2], "ok": True}
    assert receive(retry, INBOUND, stored=saved) == DeliveryDecision(True, True)
    for trace in [
        {"ok": 1, "items": [1, 2]},
        {"ok": True, "items": [2, 1]},
        {"ok": True, "items": [1, 2], "new": None},
    ]:
        retry.metadata["trace"] = trace
        with pytest.raises(MailboxError, match="REPLAY_CONFLICT"):
            receive(retry, INBOUND, stored=saved)
    retry = example("task")
    for section, key, value in [
        ("header", "priority", "HIGH"),
        ("header", "timestamp", "2026-12-23T16:00:02Z"),
        ("payload", "body", "Changed"),
    ]:
        data = example("task").to_dict()
        data[section][key] = value
        with pytest.raises(MailboxError, match="REPLAY_CONFLICT"):
            receive(validate_message(data), INBOUND, stored=retry)


def test_assignment_parent_required_and_original_pair_preserved() -> None:
    result = example("result")
    alias = example("task")
    alias.metadata["mailbox"]["to"]["name"] = "replacement"
    for parent in [
        None,
        alias,
        example("standingAssignment"),
        example("ordinaryReply"),
    ]:
        with pytest.raises(MailboxError, match="INVALID_RESPONSE"):
            receive(result, parent=parent)
    with pytest.raises(MailboxError, match="INVALID_RESPONSE"):
        receive(example("task"), INBOUND, parent=example("standaloneMail"))


def test_terminal_result_once_and_late_ack_only_affects_delivery() -> None:
    task = example("task")
    result = example("result")
    assert receive(result, parent=task) == DeliveryDecision(
        False, True, task="COMPLETED"
    )
    assert receive(result, terminal=result) == DeliveryDecision(True, True)
    assert receive(result, stored=result) == DeliveryDecision(True, True)
    second = example("result")
    second.message_id = MessageID("0a320fc3-3199-465f-a6f2-000000000099")
    with pytest.raises(MailboxError, match="RESULT_CONFLICT"):
        receive(second, parent=task, terminal=result)
    ack = example("deliveryReceipt")
    delivered = DeliveryDecision(False, False, delivery="DELIVERED")
    assert receive(ack, parent=task, terminal=result) == delivered
    assert receive(ack, stored=ack) == DeliveryDecision(True, False)
    assert receive(example("resultReceipt"), INBOUND, parent=result) == delivered


def test_extensions_and_error_never_close_task() -> None:
    task = example("task")
    accepted = example("optionalAcceptance")
    with pytest.raises(MailboxError, match="UNSUPPORTED_OPERATION"):
        receive(accepted, parent=task)
    assert receive(accepted, replace(RETURN, extensions=EXT), task) == DeliveryDecision(
        False, True, acceptance="ACCEPTED"
    )
    error = example("alternativeError")
    assert receive(error, parent=task) == DeliveryDecision(
        False, False, delivery="FAILED"
    )
    error.payload["recoverable"] = True
    assert receive(error, parent=task) == DeliveryDecision(False, False)


def test_new_items_and_progress_have_separate_task_effects() -> None:
    for kind in ("task", "standingAssignment"):
        task = example(kind)
        assert receive(task, INBOUND) == DeliveryDecision(False, True, task="OPEN")
        assert receive(task, INBOUND, stored=task) == DeliveryDecision(True, True)
    assert receive(example("standaloneMail"), INBOUND) == DeliveryDecision(False, True)
    assert receive(
        example("ordinaryReply"), parent=example("task")
    ) == DeliveryDecision(False, True)
