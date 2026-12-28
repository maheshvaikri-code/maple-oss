"""Offline Studio utilities. Never access providers, paths or worker controls."""

from typing import Any

from maple.core.mailbox import PROFILE, AgentAddress
from maple.durable import DurableError
from maple.durable.evidence import _verify


def mailbox(body: dict[str, Any]) -> dict[str, Any]:
    if (
        set(body) != {"address"}
        or not isinstance(body["address"], str)
        or len(body["address"]) > 320
    ):
        raise ValueError
    address = AgentAddress.parse(body["address"])
    return {
        "profile": PROFILE,
        "address": address.to_dict(),
        "url": address.url_component(),
    }


def compare_manifests(workspace: str, body: dict[str, Any]) -> dict[str, Any]:
    """Verify each canonical export before comparing. Never authorize promotion."""
    if set(body) != {"before", "after"}:
        raise ValueError

    def read(item: Any) -> dict[str, tuple[int, str]]:
        if (
            not isinstance(item, dict)
            or set(item) != {"text", "digest"}
            or not isinstance(item["text"], str)
            or len(item["text"]) > 16384
        ):
            raise ValueError
        try:
            return _verify(workspace, item["text"].encode(), item["digest"])
        except DurableError as exc:
            raise ValueError from exc

    before, after = read(body["before"]), read(body["after"])
    return {
        "categories": len(before),
        "different": sorted(k for k in before if before[k] != after[k]),
    }
