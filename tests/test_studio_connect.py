"""Studio reads installed state without exposing policy or invoking handlers."""

from __future__ import annotations

import json

import pytest

from maple.connect import ConnectorManager, Limits, Operation
from tools._studio_connect import Installed, lab_installation


def test_installation_tracks_policy_without_calls() -> None:
    calls: list[str] = []

    def resolve(tenant: str, alias: str) -> str:
        calls.append("resolve")
        return "secret"

    manager = ConnectorManager(
        "acme",
        audit=lambda *_: calls.append("audit"),
        resolve=resolve,
    )
    binding = Installed("acme", "sales", manager)
    op = Operation(
        "order.read",
        "secret description",
        ("id",),
        lambda *_: calls.append("call"),
        credential="secret-alias",
    )
    manager.install(
        op,
        {"secret-user": {"id": ["secret-selector"]}},
        allow_custom=True,
        limits=Limits(window=0.25, calls=10**5000),
    )
    report = binding.report("acme", "sales")
    assert "secret" not in json.dumps(report)
    assert report["operations"] == [
        {
            "operation": "order.read",
            "enabled": True,
            "actors": 1,
            "compatibility": "custom",
            "limits": {
                "calls": None,
                "window": 0.25,
                "failures": 3,
                "cooldown": 30,
                "concurrency": 8,
            },
            "circuit": "closed",
            "condition": "unknown",
        }
    ]
    manager.set_access(op.name, {})
    manager.set_enabled(op.name, False)
    changed = binding.report("acme", "sales")
    assert changed["revision"] > report["revision"]
    assert changed["operations"][0]["actors"] == 0
    assert not changed["operations"][0]["enabled"]
    manager.remove(op.name)
    assert binding.report("acme", "sales") == {
        "revision": 4,
        "operations": [],
        "truncated": False,
        "lab": False,
    }
    assert calls == []


def test_lab_and_scope() -> None:
    binding = lab_installation("acme", "support")
    with pytest.raises(ValueError):
        Installed("other", "support", binding.manager)
    with pytest.raises(ValueError):
        binding.report("acme", "sales")
    with pytest.raises(ValueError):
        binding.report("other", "support")
    report = binding.report("acme", "support")
    assert report["lab"]
    assert [row["enabled"] for row in report["operations"]] == [True, False]


def test_bounded_installation() -> None:
    manager = ConnectorManager("acme", audit=lambda *_: None)
    for i in range(129):
        operation = Operation(f"custom.read{i}", "Probe", (), lambda *_: None)
        manager.install(operation, {}, allow_custom=True)
    report = Installed("acme", "sales", manager).report("acme", "sales")
    assert report["truncated"]
    assert len(report["operations"]) == 128
