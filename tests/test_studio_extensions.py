"""Workspace projections never execute handlers or disclose private metadata."""

from dataclasses import replace
from unittest.mock import Mock

import pytest

from maple.autonomy.tools import Tool, ToolRegistry
from maple.connect import ConnectorCatalog, ConnectorRelease, Operation
from tools._studio_extensions import ExtensionPolicy, Extensions, lab_extensions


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


def test_policy_exact_kind_release_and_visibility() -> None:
    binding = lab_extensions("t", "w")
    policies = (
        ExtensionPolicy(
            "plugin", "sample.lookup", "team", ("catalog.read",), "1.0.0", True
        ),
        ExtensionPolicy(
            "plugin", "sample.lookup", "private", ("hidden",), "1.0.1", True
        ),
        ExtensionPolicy("skill", "sample.lookup", "private", ("hidden",)),
        ExtensionPolicy("skill", "inventory.look", "private", ("hidden",)),
    )
    binding = replace(binding, policies=policies)
    report = binding.report("t", "w")
    assert report["policies"] == [
        dict(
            kind="plugin",
            name="sample.lookup",
            owner="team",
            permissions=["catalog.read"],
            version="1.0.0",
            approved=True,
        )
    ]
    assert "private" not in repr(report)
    assert "hidden" not in repr(report)
    assert not replace(binding, visible=()).report("t", "w")["policies"]
    report["policies"][0]["permissions"].clear()
    assert binding.report("t", "w")["policies"][0]["permissions"] == ["catalog.read"]


def test_conflicting_declarations_disclose_neither_owner() -> None:
    policy = ExtensionPolicy("skill", "inventory.lookup", "one", ())
    binding = replace(
        lab_extensions("t", "w"), policies=(policy, replace(policy, owner="two"))
    )
    assert binding.report("t", "w")["policies"] == [
        dict(kind="skill", name="inventory.lookup", version=None, conflict=True)
    ]


def test_invalid_declarations() -> None:
    policy = ExtensionPolicy("plugin", "sample.lookup", "team", (), "1.0.0", False)
    for change in (
        dict(kind="unknown"),
        dict(name="*"),
        dict(owner="<script>"),
        dict(permissions=("bad permission",)),
        dict(permissions=("read", "read")),
        dict(permissions=("read",) * 33),
        dict(version="1.*"),
        dict(version=None),
        dict(kind="skill"),
        dict(approved=1),
    ):
        with pytest.raises(ValueError):
            replace(policy, **change)
    with pytest.raises(ValueError):
        replace(lab_extensions("t", "w"), policies=(policy,) * 4097)
