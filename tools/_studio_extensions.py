"""Read-only extension metadata from workspace-dedicated host bindings."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from maple.autonomy.tools import Tool, ToolRegistry
from maple.connect import ConnectorCatalog, ConnectorRelease, Operation
from maple.core.result import Result

_MAX_ROWS = 128
_NAME = re.compile(r"[a-z][a-z0-9_.-]{0,63}")
_HOOKS = ("before_tool", "after_tool", "on_error")


@dataclass(frozen=True, repr=False)
class Extensions:
    """Host explicitly approves public identifiers and declares hook presence."""

    tenant: str
    workspace: str
    registry: ToolRegistry
    hooks: tuple[str, ...]
    catalog: ConnectorCatalog
    visible: tuple[str, ...]
    lab: bool = False

    def __post_init__(self) -> None:
        if (
            not self.tenant
            or not self.workspace
            or type(self.registry) is not ToolRegistry
            or type(self.catalog) is not ConnectorCatalog
            or type(self.lab) is not bool
            or type(self.hooks) is not tuple
            or any(type(h) is not str or h not in _HOOKS for h in self.hooks)
            or len(set(self.hooks)) != len(self.hooks)
            or type(self.visible) is not tuple
            or len(self.visible) > 4096
            or any(type(n) is not str or not _NAME.fullmatch(n) for n in self.visible)
        ):
            raise ValueError("Invalid extension binding")

    def report(self, tenant: str, workspace: str) -> dict[str, Any]:
        if (tenant, workspace) != (self.tenant, self.workspace):
            raise ValueError("Extension scope mismatch")
        visible = set(self.visible)
        skills = []
        for name in sorted(visible):
            found = self.registry.get(name)
            if found.is_err():
                continue
            tool = found.unwrap()
            if (
                type(tool) is Tool
                and type(tool.name) is str
                and tool.name == name
                and type(tool.requires_approval) is bool
            ):
                skills.append({"name": name, "approval": tool.requires_approval})
                if len(skills) > _MAX_ROWS:
                    break
        plugins = [
            dict(
                name=row["operation"],
                version=row["version"],
                approval=row["approval"],
                credential=row["credential_required"],
            )
            for row in self.catalog.search()
            if row["operation"] in visible and type(row["approval"]) is bool
        ]
        return {
            "skills": skills[:_MAX_ROWS],
            "hooks": list(self.hooks),
            "plugins": plugins[:_MAX_ROWS],
            "truncated": max(len(skills), len(plugins)) > _MAX_ROWS,
            "lab": self.lab,
        }


def lab_extensions(tenant: str, workspace: str) -> Extensions:
    registry = ToolRegistry()
    registry.register(
        Tool("inventory.lookup", "Synthetic lookup", {}, lambda: Result.ok({}))
    )
    operation = Operation("sample.lookup", "Synthetic catalog", ("id",), lambda *_: {})
    catalog = ConnectorCatalog([ConnectorRelease(operation, "1.0.0", "lab", True)])
    return Extensions(
        tenant,
        workspace,
        registry,
        ("before_tool", "after_tool"),
        catalog,
        ("inventory.lookup", "sample.lookup"),
        lab=True,
    )
