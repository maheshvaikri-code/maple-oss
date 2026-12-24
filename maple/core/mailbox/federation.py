# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Pure inbound mailbox decisions. The host authenticates and commits."""

from dataclasses import dataclass
from typing import Optional, Tuple

from ..message import Message
from ..types import AgentID
from .profile import encode_message, validate_response
from .types import AgentAddress, MailboxError, normalize_domain

__all__ = ["PeerBinding", "DeliveryDecision", "plan_delivery"]


@dataclass(frozen=True)
class PeerBinding:
    """One host-authorized inbound route with bilaterally enabled extensions."""

    remote_gateway: str
    local_gateway: str
    remote: AgentAddress
    local: AgentAddress
    extensions: Tuple[str, ...] = ()

    def __post_init__(self) -> None:
        for gateway in (self.remote_gateway, self.local_gateway):
            if not AgentID.validate(gateway) or gateway.endswith("\n"):
                raise MailboxError("INVALID_BINDING")
        if not isinstance(self.remote, AgentAddress) or not isinstance(
            self.local, AgentAddress
        ):
            raise MailboxError("INVALID_BINDING")
        if type(self.extensions) is not tuple or any(
            type(item) is not str or item != "TASK_ACCEPTED" for item in self.extensions
        ):
            raise MailboxError("UNSUPPORTED_OPERATION")


@dataclass(frozen=True)
class DeliveryDecision:
    """Only non-None fields propose changes. Reuse a duplicate's saved ACK."""

    duplicate: bool
    ack_required: bool
    delivery: Optional[str] = None
    acceptance: Optional[str] = None
    task: Optional[str] = None


def plan_delivery(
    message: Message,
    *,
    binding: PeerBinding,
    authenticated_domain: str,
    stored: Optional[Message] = None,
    parent: Optional[Message] = None,
    terminal: Optional[Message] = None,
) -> DeliveryDecision:
    """Check a direct peer and propose changes against a committed snapshot.

    Supply trusted binding and authenticated connection facts independently
    of the envelope. Look up stored by authenticated domain and message ID,
    parent by the response reference, and terminal by assignment. An exact
    committed retry needs no parent. Reject invalid facts with MailboxError.
    Commit atomically before sending an ACK. A permanent ERROR proposes
    FAILED only for unconfirmed delivery. Never downgrade confirmed delivery.
    """
    if not isinstance(binding, PeerBinding):
        raise MailboxError("INVALID_BINDING")
    if normalize_domain(authenticated_domain) != binding.remote.domain:
        raise MailboxError("UNAUTHORIZED_ORIGIN")
    extensions = binding.extensions
    raw = encode_message(message, extensions=extensions)
    box = message.metadata["mailbox"]
    if (
        message.sender != binding.remote_gateway
        or box["from"] != binding.remote.to_dict()
    ):
        raise MailboxError("UNAUTHORIZED_SENDER")
    if (
        message.receiver != binding.local_gateway
        or box["to"] != binding.local.to_dict()
    ):
        raise MailboxError("NONLOCAL_DESTINATION")

    kind = message.message_type
    duplicate = stored is not None
    if stored is not None and raw != encode_message(stored, extensions=extensions):
        raise MailboxError("REPLAY_CONFLICT")
    if kind == "TASK_RESULT" and terminal is not None:
        if raw != encode_message(terminal, extensions=extensions):
            raise MailboxError("RESULT_CONFLICT")
        duplicate = True
    if parent is not None:
        validate_response(message, parent, extensions=extensions)
    elif "inReplyTo" in box and not duplicate:
        raise MailboxError("INVALID_RESPONSE")

    ack_required = kind not in ("ACK", "ERROR")
    if duplicate:
        return DeliveryDecision(True, ack_required)
    if kind == "ACK":
        return DeliveryDecision(False, False, delivery="DELIVERED")
    if kind == "ERROR":
        return DeliveryDecision(
            False, False, delivery=None if message.payload["recoverable"] else "FAILED"
        )
    if kind == "TASK_ACCEPTED":
        return DeliveryDecision(False, True, acceptance="ACCEPTED")
    if kind == "TASK_RESULT":
        return DeliveryDecision(False, True, task="COMPLETED")
    if kind in ("TASK_REQUEST", "STANDING_TASK"):
        return DeliveryDecision(False, True, task="OPEN")
    return DeliveryDecision(False, True)
