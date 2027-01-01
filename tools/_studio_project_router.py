"""Bind authenticated requests to whole Studio sources, never browser-selected DSNs."""

from __future__ import annotations

from contextlib import ExitStack
from pathlib import Path
from typing import Any, Callable

from tools._studio_data import StudioData
from tools._studio_directory import Conflict
from tools._studio_projects import Projects

Sources = dict[str, StudioData]
Factory = Callable[[str, str, str], Sources]
# Explicit read routes for local business data. New operations fail closed.
_READ = {
    "/api/snapshot",
    "/api/inspect",
    "/api/operations",
    "/api/ecosystem",
    "/api/agent-fleet",
    "/api/agent-harness",
    "/api/history",
    "/api/timeline",
    "/api/investigate",
    "/api/incidents",
    "/api/trends",
    "/api/comparison",
    "/api/installed",
    "/api/campaign",
    "/api/extensions",
    "/api/distributed",
    "/api/connect",
}


class Router:
    CAPACITY = 6

    def __init__(self, projects: Projects, factory: Factory | None = None):
        self.catalog = projects
        self.factory = factory
        self.sources: dict[str, Sources] = {}

    def attach(self, server: Any) -> None:
        data = server.data
        if (
            not isinstance(data, StudioData)
            or server.identity
            or server.control
            or data.role not in ("author", "reviewer")
        ):
            raise ValueError("Project listeners require dedicated local roles")
        with self.catalog.guard("author", self.catalog.default) as context:
            if (data._tenant, data._workspace) != context[:2]:
                raise ValueError("Mismatched default project")
            group = self.sources.setdefault(self.catalog.default, {})
            if data.role in group and group[data.role] is not data:
                raise ValueError("Duplicate project listener")
            group[data.role] = data
            if self.factory and data.role == "author":
                self._meter(self.catalog.default, data)
        server.projects = self

    def _meter(self, scope: str, data: StudioData) -> None:
        handler = vars(data)["lab_ecosystem"]

        def meter(limit: int | None, paused: bool | None) -> dict[str, Any]:
            lab = handler.__self__
            return dict(lab.project_meter(limit, paused))

        self.catalog.meter(scope, meter)

    def _source(self, role: str, scope: str) -> StudioData:
        with self.catalog.guard(role, scope) as context:
            if scope not in self.sources and self.factory:
                if len(self.sources) >= self.CAPACITY:
                    raise Conflict("Disposable runtime capacity reached")
                group = self.factory(*context)
                if set(group) != {"author", "reviewer"} or any(
                    (data._tenant, data._workspace, data.role) != (*context[:2], key)
                    for key, data in group.items()
                ):
                    raise PermissionError
                self._meter(scope, group["author"])
                self.sources[scope] = group
            data = self.sources.get(scope, {}).get(role)
            if not data or (data._tenant, data._workspace, data.role) != (
                *context[:2],
                role,
            ):
                raise PermissionError
            return data

    def dispatch(
        self,
        role: str,
        scope: str,
        path: str,
        body: dict[str, Any],
        action: Callable[[StudioData], object],
    ) -> object:
        # No project switch can rebind an in-flight request. Membership removal
        # waits for work already admitted and fences the next operation.
        with self.catalog.lock:
            if path == "/api/projects":
                if body.get("op") == "select":
                    current = self.catalog.request(role, scope, {})
                    if body.get("revision") != current["revision"]:
                        raise Conflict("Refresh projects")
                    if (
                        set(body) != {"op", "revision", "scope"}
                        or type(body["scope"]) is not str
                        or type(body["revision"]) is not int
                    ):
                        raise ValueError
                    self._source(role, body["scope"])
                result = self.catalog.request(role, scope, body)
                if self.factory and len(self.sources) >= self.CAPACITY:
                    for project in result["projects"]:
                        for env in project["environments"].values():
                            if env["id"] not in self.sources:
                                env.update(available=False, capacityReached=True)
                return result
            if not self.factory and (
                not scope
                or path not in _READ
                or (
                    body
                    and path
                    in {"/api/ecosystem", "/api/agent-fleet", "/api/agent-harness"}
                )
            ):
                raise PermissionError
            # Provision only on explicit selection, never on an arbitrary header.
            scope = scope or self.catalog.default
            if scope not in self.sources:
                raise PermissionError
            return action(self._source(role, scope))


def lab_router(root: Path, stack: ExitStack, factory: Factory) -> Router:
    projects = Projects(
        root / "projects", lab=True, org="northstar", name="procurement"
    )
    stack.callback(projects.close)
    return Router(projects, factory)
