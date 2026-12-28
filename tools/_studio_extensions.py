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
_VERSION = re.compile(r"(?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2}")


def _identifier(value: object) -> bool:
    return type(value) is str and bool(_NAME.fullmatch(value))


@dataclass(frozen=True, repr=False)
class ExtensionPolicy:
    """Public labels supplied by the host. An empty tuple declares no permissions."""

    kind: str
    name: str
    owner: str | None = None
    permissions: tuple[str, ...] | None = None
    version: str | None = None
    approved: bool | None = None

    def __post_init__(self) -> None:
        if (
            type(self.kind) is not str
            or self.kind not in ("skill", "hook", "plugin")
            or not _identifier(self.name)
            or (self.kind == "hook" and self.name not in _HOOKS)
            or (self.owner is not None and not _identifier(self.owner))
        ):
            raise ValueError("Invalid extension identity")
        if self.permissions is not None and (
            type(self.permissions) is not tuple
            or len(self.permissions) > 32
            or not all(map(_identifier, self.permissions))
            or len(set(self.permissions)) != len(self.permissions)
        ):
            raise ValueError("Invalid extension permissions")
        if self.kind == "plugin":
            if (
                type(self.version) is not str
                or not _VERSION.fullmatch(self.version)
                or (self.approved is not None and type(self.approved) is not bool)
            ):
                raise ValueError("Invalid plugin release")
        elif self.version is not None or self.approved is not None:
            raise ValueError("Only plugins have release pins")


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
    policies: tuple[ExtensionPolicy, ...] = ()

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
            or type(self.policies) is not tuple
            or len(self.policies) > 4096
            or any(type(p) is not ExtensionPolicy for p in self.policies)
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
        # Limit disclosure to the exact entries in this response, including truncation.
        shown: set[tuple[str, str, str | None]] = {
            ("skill", str(skill["name"]), None) for skill in skills[:_MAX_ROWS]
        }
        shown.update(("hook", hook, None) for hook in self.hooks)
        shown.update(
            ("plugin", row["name"], row["version"]) for row in plugins[:_MAX_ROWS]
        )
        policies: dict[tuple[str, str, str | None], dict[str, Any]] = {}
        for policy in self.policies:
            key = policy.kind, policy.name, policy.version
            if key not in shown:
                continue
            if key in policies:
                policies[key] = dict(
                    kind=policy.kind,
                    name=policy.name,
                    version=policy.version,
                    conflict=True,
                )
                continue
            policies[key] = dict(
                kind=policy.kind,
                name=policy.name,
                version=policy.version,
                owner=policy.owner,
                permissions=(
                    list(policy.permissions) if policy.permissions is not None else None
                ),
                approved=policy.approved,
            )
        return {
            "policies": list(policies.values()),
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
    catalog = ConnectorCatalog(
        [
            ConnectorRelease(operation, "1.0.0", "lab", True),
            ConnectorRelease(operation, "1.1.0", "candidate", True),
        ]
    )
    return Extensions(
        tenant,
        workspace,
        registry,
        ("before_tool", "after_tool"),
        catalog,
        ("inventory.lookup", "sample.lookup"),
        lab=True,
        policies=(
            ExtensionPolicy(
                "skill", "inventory.lookup", "lab-stock", ("inventory.read",)
            ),
            ExtensionPolicy("hook", "before_tool", "lab-review", ("approval.check",)),
            ExtensionPolicy(
                "plugin",
                "sample.lookup",
                "lab-connect",
                ("catalog.read",),
                "1.0.0",
                True,
            ),
            ExtensionPolicy(
                "plugin",
                "sample.lookup",
                "lab-connect",
                ("catalog.read",),
                "1.1.0",
                False,
            ),
        ),
    )
