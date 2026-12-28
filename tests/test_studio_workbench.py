"""Private workbench contracts and evidence checks."""

from hashlib import sha256

import pytest

from maple.durable._inventory import CATEGORIES
from maple.durable.evidence import _encode
from tools._studio_workbench import compare_manifests, mailbox


def test_mailbox_wire_address() -> None:
    result = mailbox({"address": "research#aroora.ai"})
    assert result["address"] == {"name": "research", "domain": "aroora.ai"}
    assert result["url"] == "research%23aroora.ai"
    invalid: list[dict[str, object]] = [
        {"address": []},
        {"address": "bad"},
        {"address": "a#b.ai", "send": True},
    ]
    for request in invalid:
        with pytest.raises(ValueError):
            mailbox(request)


def test_recovery_requires_two_exact_scoped_manifests() -> None:
    def fixture(workspace: str, count: int) -> dict[str, str]:
        raw = _encode(workspace, {name: (count, "0" * 64) for name in CATEGORIES})
        return {"text": raw.decode(), "digest": sha256(raw).hexdigest()}

    original = fixture("lab", 1)
    request = {"before": original, "after": original}
    assert compare_manifests("lab", request)["different"] == []
    changed = dict(request, after=fixture("lab", 2))
    assert compare_manifests("lab", changed)["different"] == sorted(CATEGORIES)
    for bad in (
        None,
        fixture("other", 1),
        dict(original, text="{}"),
        dict(original, extra=True),
    ):
        with pytest.raises(ValueError):
            compare_manifests("lab", dict(request, after=bad))
