"""Workspace projections never execute handlers or disclose private metadata."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from maple.autonomy.tools import Tool, ToolRegistry
from maple.connect import ConnectorCatalog, ConnectorRelease, Operation
from tools._studio_extensions import Extensions, lab_extensions


@pytest.mark.parametrize("scope", [("other", "w"), ("t", "other")])
def test_scope(scope: tuple[str, str]) -> None:
    with pytest.raises(ValueError):
        lab_extensions("t", "w").report(*scope)


def test_host_filter_and_missing_gates() -> None:
    handler = Mock(side_effect=AssertionError)
    registry = ToolRegistry()
    for name in ("public.read", "secret", "<script>"):
        registry.register(Tool(name, "secret", {"secret": True}, handler, True))
    op = Operation("public.read", "secret", ("secret",), handler, True, "secret")
    catalog = ConnectorCatalog([ConnectorRelease(op, "1.2.3", "secret", True)])
    binding = Extensions("t", "w", registry, (), catalog, ("public.read",))
    report = binding.report("t", "w")
    assert report["skills"] == [{"name": "public.read", "approval": True}]
    assert report["hooks"] == []
    assert report["plugins"] == [
        {
            "name": "public.read",
            "version": "1.2.3",
            "approval": True,
            "credential": True,
        }
    ]
    assert "secret" not in repr(report)
    handler.assert_not_called()
    with pytest.raises(ValueError):
        replace(binding, hooks=("secret",))
    with pytest.raises(ValueError):
        replace(binding, visible=("<script>",))
    registry.list_tools()[0].requires_approval = "secret"  # type: ignore[assignment]
    assert binding.report("t", "w")["skills"] == []


def test_bounded_lab() -> None:
    binding = lab_extensions("t", "w")
    names = tuple(f"sample{i}" for i in range(129))
    for name in names:
        binding.registry.register(Tool(name, "", {}, Mock()))
    report = replace(binding, visible=names).report("t", "w")
    assert report["truncated"] and len(report["skills"]) == 128
    assert report["lab"] and report["hooks"] == ["before_tool", "after_tool"]
