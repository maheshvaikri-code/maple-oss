# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Optional MAPLE mailbox profile. The host owns authentication and commits."""

from .federation import DeliveryDecision, PeerBinding, plan_delivery
from .profile import (
    PROFILE,
    REQUIRED_KINDS,
    ParentRef,
    build_message,
    decode_message,
    encode_message,
    validate_message,
    validate_response,
)
from .types import (
    ADDRESS_SEPARATOR,
    PACKET_LIMIT,
    AgentAddress,
    ContextPacket,
    MailboxError,
)

__all__ = [
    "PROFILE",
    "REQUIRED_KINDS",
    "ADDRESS_SEPARATOR",
    "PACKET_LIMIT",
    "AgentAddress",
    "ContextPacket",
    "MailboxError",
    "ParentRef",
    "build_message",
    "decode_message",
    "encode_message",
    "validate_message",
    "validate_response",
    "PeerBinding",
    "DeliveryDecision",
    "plan_delivery",
]
