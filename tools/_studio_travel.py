"""Tenant-bound, offline Time Travel profile for the dedicated Studio listener."""

from __future__ import annotations

from typing import Any

from tools._workspace_state import Conflict
from tools._workspace_team import Reader

ASSETS = {
    "/": ("travel.html", "text/html"),
    "/travel.js": ("travel.js", "text/javascript"),
    "/travel.css": ("travel.css", "text/css"),
}
_FIELDS = {
    "/api/snapshot": set(),
    "/api/replay": {"id", "index"},
    "/api/compare": {"left", "right"},
    "/api/branch": {"id", "digest", "index", "changes", "requestId"},
}


class TravelReader(Reader):
    """Share only the frozen reader binding. Each call gets a fresh lab handle."""

    routes = frozenset(_FIELDS)

    def snapshot(self) -> dict[str, Any]:
        return self.action("/api/snapshot", {})

    def action(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        from maple.timetravel import TimeTravel
        from maple.timetravel._store import JournalConflict

        if body.keys() != _FIELDS.get(path):
            raise ValueError("Invalid debugger request")
        travel = TimeTravel(self.store._db, self.tenant)
        # Pass JSON primitives unchanged to the API's strict UUID, revision,
        # integer and offline setting validators. Scope never comes from JSON.
        try:
            if path == "/api/snapshot":
                return dict(tenant=self.tenant, runs=travel.history())
            if path == "/api/replay":
                return dict(frame=travel.replay(body["id"], body["index"]))
            if path == "/api/compare":
                return travel.compare(body["left"], body["right"])
            if path == "/api/branch":
                run = travel.fork(
                    body["id"],
                    body["digest"],
                    body["index"],
                    body["changes"],
                    body["requestId"],
                )
                return dict(run=run, comparison=travel.compare(body["id"], run["id"]))
        except (LookupError, JournalConflict) as exc:
            raise Conflict("Unavailable revision or conflicting branch") from exc
        raise ValueError("Unknown debugger operation")
