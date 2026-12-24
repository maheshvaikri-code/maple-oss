# MAPLE creator: Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

"""Private two-stage workflow with a committed choice and one keyed effect."""

from __future__ import annotations

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Any, Callable, Mapping

from .client import DurableClient, definition
from .db import Database, DurableError
from .worker import DurableWorker


@dataclass(frozen=True)
class ConditionalPlan:
    """Pin allowed routes. Version changes to selector or provider code separately."""

    name: str
    version: str
    routes: tuple[str, ...]

    def __post_init__(self) -> None:
        if (
            type(self.routes) is not tuple
            or not 1 <= len(self.routes) <= 16
            or not all(
                type(route) is str and re.fullmatch(r"[A-Za-z0-9_.-]{1,128}", route)
                for route in self.routes
            )
            or len(set(self.routes)) != len(self.routes)
        ):
            raise DurableError("INVALID_ROUTES")
        definition(self.name, self.version, self.steps())

    @property
    def _selection(self) -> str:
        # A step name binds the allowlist to the existing immutable definition.
        manifest = "\n".join(sorted(self.routes)).encode("ascii")
        return "select." + sha256(manifest).hexdigest()

    def steps(self) -> list[list[dict[str, Any]]]:
        return [
            [{"name": self._selection, "policy": "pure"}],
            [{"name": "effect", "policy": "keyed"}],
        ]

    def define(self, db: Database, workspace: str) -> None:
        db.define(workspace, self.name, self.version, self.steps())

    def submit(self, client: DurableClient, key: str, payload: object) -> Any:
        return client.submit(key, self.name, self.version, payload, self.steps())

    def worker(
        self,
        db: Database,
        workspace: str,
        agent_id: str,
        selector: Callable[[object], str],
        effects: Mapping[str, Callable[[object, str], object]],
    ) -> DurableWorker:
        """Bind trusted local code. Each provider must deduplicate by task ID."""
        handlers = dict(effects)
        if (
            not callable(selector)
            or handlers.keys() != set(self.routes)
            or not all(callable(handler) for handler in handlers.values())
        ):
            raise DurableError("INVALID_HANDLERS")
        spec = definition(self.name, self.version, self.steps())
        if (
            db.call("matches_definition", workspace, self.name, self.version, spec)
            is not True
        ):
            raise DurableError("PLAN_MISMATCH")

        selection = self._selection

        def checked(route: object) -> str:
            if type(route) is not str or route not in handlers:
                raise DurableError("INVALID_ROUTE")
            return route

        def select(payload: object, prior: dict[str, Any], key: str) -> str:
            if prior:
                raise DurableError("PLAN_MISMATCH")
            return checked(selector(payload))

        def dispatch(payload: object, prior: dict[str, Any], key: str) -> object:
            if prior.keys() != {selection}:
                raise DurableError("PLAN_MISMATCH")
            route = checked(prior[selection])
            return {"route": route, "result": handlers[route](payload, key)}

        return DurableWorker(
            db,
            workspace,
            agent_id,
            self.name,
            self.version,
            {selection: select, "effect": dispatch},
        )
