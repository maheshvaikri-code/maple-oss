"""Run a private MAPLE management console. Never proxy or forward it."""

from __future__ import annotations

import argparse
import json
import os
import secrets
from dataclasses import replace
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from socket import socket
from threading import BoundedSemaphore
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from tools._studio_project_router import Router

from maple._http_contract import decode_object, finish_rejection, json_length
from maple.durable import Database, DurableError
from maple.observe import Ledger
from tools._loopback_http import LoopbackHTTPServer
from tools._studio_control import Control
from tools._studio_data import StudioData
from tools._studio_directory import Conflict, Directory, DirectoryUnavailable
from tools._studio_graph_runtime import ReleaseDesk
from tools._studio_history import history, investigate, timeline
from tools._studio_identity import Admin, Identity, enroll, load_identity
from tools._studio_lifecycle import Life
from tools._studio_pg_scheduler import PgLedger
from tools._studio_receiver import Receiver
from tools._studio_travel import ASSETS as _TRAVEL_ASSETS
from tools._studio_travel import TravelReader
from tools._studio_workbench import compare_manifests, mailbox
from tools._workspace_enterprise import AgentReport
from tools._workspace_state import Conflict as WorkspaceConflict
from tools._workspace_team import Reader
from tools.studio_fleet import delivery_args, runtime_database

_LIFE_REQUESTS = ("life_pause", "life_resume", "life_revoke", "life_rotate")
_LIFE_ACTIONS = (*_LIFE_REQUESTS, "life_approve", "life_reject")
_GRAPH_ASSETS = {
    "/designer/app.js": ("app.js", "text/javascript"),
    "/designer/canvas.js": ("canvas.js", "text/javascript"),
    "/designer/style.css": ("style.css", "text/css"),
    "/designer/canvas.css": ("canvas.css", "text/css"),
}
_ASSETS = {
    "/graph-components.js": ("graph-components.js", "text/javascript"),
    "/graph-operations.js": ("graph-operations.js", "text/javascript"),
    "/graph-project.js": ("graph-project.js", "text/javascript"),
    "/graph-advanced.css": ("graph-advanced.css", "text/css"),
    "/graph-lifecycle.js": ("graph-lifecycle.js", "text/javascript"),
    "/graph-lifecycle.css": ("graph-lifecycle.css", "text/css"),
    "/graph-runtime.js": ("graph-runtime.js", "text/javascript"),
    "/graph-runtime.css": ("graph-runtime.css", "text/css"),
    "/production.js": ("production.js", "text/javascript"),
    "/production.css": ("production.css", "text/css"),
    "/graph-threads.js": ("graph-threads.js", "text/javascript"),
    "/graph-designer.js": ("graph-designer.js", "text/javascript"),
    "/graph-designer.css": ("graph-designer.css", "text/css"),
    "/graph-compose.js": ("graph-compose.js", "text/javascript"),
    "/projects.js": ("projects.js", "text/javascript"),
    "/projects.css": ("projects.css", "text/css"),
    "/": ("index.html", "text/html"),
    "/control.js": ("control.js", "text/javascript"),
    "/control.css": ("control.css", "text/css"),
    "/operations.js": ("operations.js", "text/javascript"),
    "/operations.css": ("operations.css", "text/css"),
    "/directory.js": ("directory.js", "text/javascript"),
    "/directory.css": ("directory.css", "text/css"),
    "/capabilities.js": ("capabilities.js", "text/javascript"),
    "/states.js": ("states.js", "text/javascript"),
    "/incidents.js": ("incidents.js", "text/javascript"),
    "/trends.js": ("trends.js", "text/javascript"),
    "/submissions.js": ("submissions.js", "text/javascript"),
    "/routes.js": ("routes.js", "text/javascript"),
    "/routes.css": ("routes.css", "text/css"),
    "/extensions.js": ("extensions.js", "text/javascript"),
    "/distributed.js": ("distributed.js", "text/javascript"),
    "/builder.js": ("builder.js", "text/javascript"),
    "/builder.css": ("builder.css", "text/css"),
    "/workflow-project.css": ("workflow-project.css", "text/css"),
    "/workflow-project.js": ("workflow-project.js", "text/javascript"),
    "/comparison.js": ("comparison.js", "text/javascript"),
    "/installed.js": ("installed.js", "text/javascript"),
    "/sandbox.js": ("sandbox.js", "text/javascript"),
    "/workbench.js": ("workbench.js", "text/javascript"),
    "/harness.js": ("harness.js", "text/javascript"),
    "/harness.css": ("harness.css", "text/css"),
    "/agent-fleet.js": ("agent-fleet.js", "text/javascript"),
    "/agent-fleet.css": ("agent-fleet.css", "text/css"),
    "/studio.js": ("studio.js", "text/javascript"),
    "/studio.css": ("studio.css", "text/css"),
    "/ecosystem.css": ("ecosystem.css", "text/css"),
    "/ecosystem.js": ("ecosystem.js", "text/javascript"),
}
_CSP = (
    "default-src 'none'; frame-ancestors 'none'; script-src 'self'; "
    "style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'"
)


def _browser_safe(value: object) -> bool:
    """Keep every integer exact through JSON.parse and draft serialization."""
    if isinstance(value, int):
        return abs(value) < 2**53
    if isinstance(value, dict):
        return all(_browser_safe(item) for item in value.values())
    if isinstance(value, (tuple, list)):
        return all(_browser_safe(item) for item in value)
    return True


class StudioServer(LoopbackHTTPServer):
    daemon_threads = False

    def __init__(
        self,
        data: StudioData | Admin | Reader | ReleaseDesk,
        *,
        identity: Identity | None = None,
        control: Control | None = None,
    ) -> None:
        if isinstance(data, Reader) and (identity is not None or control is not None):
            raise ValueError("Isolated team report requires a dedicated listener")
        if isinstance(data, ReleaseDesk) and (identity is None or control is not None):
            raise ValueError("Release controls require a dedicated managed identity")
        if isinstance(data, Admin) and identity is None:
            raise ValueError("Directory administration requires MFA")
        if (
            isinstance(data, StudioData)
            and vars(data).get("production_runtime")
            and identity is None
        ):
            raise ValueError("Production execution requires a managed identity")
        if identity is not None and identity.source is not data:
            raise ValueError("Identity bound to a different operator")
        if control is not None and control.identity is not identity:
            raise ValueError("Fleet bound to a different identity")
        self.projects: Router | None = None
        self.control = control
        self.identity = identity
        self.data = data
        self.token = secrets.token_urlsafe(32) if identity is None else ""
        self.slots = BoundedSemaphore(12)
        super().__init__(("127.0.0.1", 0), _Handler)
        self.origin = f"http://127.0.0.1:{self.server_port}"

    def server_close(self) -> None:
        super().server_close()
        if isinstance(self.data, StudioData):
            self.data.close()
        if self.identity:
            self.identity.shutdown()

    def verify_request(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> bool:
        return self.slots.acquire(blocking=False)

    def process_request_thread(
        self, request: socket | tuple[bytes, socket], client_address: tuple[str, int]
    ) -> None:
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.slots.release()


class _Handler(BaseHTTPRequestHandler):
    server: StudioServer
    timeout = 5
    access = ""

    def log_message(self, format: str, *args: object) -> None:
        return

    def _send(self, code: int, body: bytes, media: str = "application/json") -> None:
        self.send_response(code)
        if code == 429:
            self.send_header("Retry-After", "60")
        self.send_header("Content-Type", media + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", _CSP)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header("Referrer-Policy", "no-referrer")
        self.end_headers()
        self.wfile.write(body)
        if code >= 400 and self.command == "POST":
            self.close_connection = True
            finish_rejection(self.connection)

    def _local(self) -> bool:
        return self.headers.get_all("Host") == [f"127.0.0.1:{self.server.server_port}"]

    def do_GET(self) -> None:
        if not self._local():
            self._send(403, b"{}")
            return
        source = self.server.data
        if isinstance(source, Reader):
            assets = (
                _TRAVEL_ASSETS
                if isinstance(source, TravelReader)
                else {
                    "/": ("team.html", "text/html"),
                    "/team.js": ("team.js", "text/javascript"),
                    "/team.css": ("team.css", "text/css"),
                }
            )
            asset = assets.get(self.path)
            if asset is None:
                self._send(404, b"{}")
                return
            name, kind = asset
            self._send(
                200, (Path(__file__).parent / "studio" / name).read_bytes(), kind
            )
            return
        identity = self.server.identity
        if self.path == "/auth/mode":
            mode = dict(
                mode=identity.mode if identity else "key",
                role=source.role,
                tenant=source._tenant if identity else "",
                workspace=source._workspace if identity else "",
            )
            if self.server.projects:
                mode["projects"] = True
            self._send(200, json.dumps(mode).encode())
            return
        route = self.path
        if (
            identity
            and identity.mode == "oidc"
            and route.partition("?")[0] == "/auth/callback"
        ):
            route = "/"
        if route in _GRAPH_ASSETS:
            from importlib.resources import files

            name, kind = _GRAPH_ASSETS[route]
            path = files("maple.designer").joinpath("static").joinpath(name)
            self._send(200, path.read_bytes(), kind)
            return
        asset = _ASSETS.get(route)
        if not asset:
            self._send(404, b"{}")
            return
        name, kind = asset
        self._send(200, (Path(__file__).parent / "studio" / name).read_bytes(), kind)

    def do_POST(self) -> None:
        travel = (
            isinstance(self.server.data, TravelReader)
            and self.path in self.server.data.routes
        )
        budget = (
            isinstance(self.server.data, AgentReport)
            and self.server.data.writable
            and self.path == "/api/budget"
        )
        if (
            isinstance(self.server.data, Reader)
            and self.path != "/api/snapshot"
            and not budget
            and not travel
        ):
            self._send(403, b"{}")
            return
        auth = self.headers.get_all("Authorization", [])
        identity = self.server.identity
        login = identity is not None and self.path in (
            "/auth/start",
            "/auth/finish",
            "/auth/login",
        )
        if (
            not self._local()
            or self.headers.get_all("Origin") != [self.server.origin]
            or len(auth) != (0 if login else 1)
            or (not login and not self._authorize(auth[0], {}, preflight=True))
        ):
            self._send(403, b"{}")
            return
        try:
            size = json_length(self.headers, digits=7)
            if self.path == "/api/graph-designer" and size > 512 * 1024:
                raise ValueError
            if size > (
                16384
                if self.path.startswith("/auth/")
                or self.path
                in (
                    "/api/ecosystem",
                    "/api/agent-fleet",
                    "/api/agent-harness",
                    "/api/projects",
                )
                else 1048576
            ):
                raise ValueError
            raw = self.rfile.read(size)
            if len(raw) != size:
                raise ValueError
            body = decode_object(raw, max_depth=12)
            if not _browser_safe(body):
                self._send(400 if travel else 422, b"{}")
                return
            if login and identity:
                status, reply = identity.authenticate(
                    self.path, self.server.origin, body
                )
                self._send(status, json.dumps(reply).encode())
                return
            if not self._authorize(auth[0], body):
                self._send(403, b"{}")
                return
            if self.path in ("/auth/logout", "/auth/activity", "/auth/check"):
                self._send(200, b"{}")
                return
            if isinstance(self.server.data, ReleaseDesk) and (
                self.path not in ("/api/snapshot", "/api/graph-runtime")
                or self.server.projects
                or not identity
            ):
                self._send(403, b"{}")
                return
            if isinstance(self.server.data, Reader) and body and not (budget or travel):
                self._send(400, b"{}")
                return
            if self.path == "/api/ecosystem":
                data = self.server.data
                if not isinstance(data, StudioData) or (
                    body
                    and (
                        identity is not None
                        or data.role != "author"
                        or not callable(vars(data).get("lab_ecosystem"))
                    )
                ):
                    self._send(403, b"{}")
                    return
            if self.path == "/api/submissions" and not self._submissions_enabled(
                self.server.data
            ):
                self._send(403, b"{}")
                return
            if self.path == "/api/lab-connect" and not self._connect_enabled(
                self.server.data
            ):
                self._send(403, b"{}")
                return
            if self.path == "/api/lab-review" and not self._lab_enabled(
                self.server.data
            ):
                self._send(403, b"{}")
                return
            if self.path == "/api/sandbox" and (
                self.server.data.role != "author"
                or (identity and self.access != "author")
            ):
                self._send(403, b"{}")
                return
            restricted = {"/api/decide": "reviewer", "/api/propose": "author"}
            if (
                self.path in restricted
                and (
                    self.server.data.role != restricted[self.path]
                    or self.access != restricted[self.path]
                )
                and identity
            ):
                self._send(403, b"{}")
                return
            if self.path == "/api/control" and body:
                op = body.get("op")
                required = (
                    "author"
                    if op in ("request", "requeue", "pool_request", *_LIFE_REQUESTS)
                    else "reviewer"
                )
                if self.access != required or self.server.data.role != required:
                    self._send(403, b"{}")
                    return
            try:
                scopes = self.headers.get_all("X-Maple-Project", [])
                if (
                    self.path == "/api/submissions"
                    and body.get("op") == "workflow"
                    and (
                        not scopes
                        or not self.server.projects
                        or not self.server.projects.factory
                    )
                ):
                    self._send(403, b"{}")
                    return
                if self.path == "/api/graph-lifecycle" and not scopes:
                    raise PermissionError
                if len(scopes) > 1 or (
                    scopes and (not self.server.projects or not scopes[0])
                ):
                    raise PermissionError
                if self.server.projects:
                    if self.path == "/api/graph-runtime":
                        raise PermissionError
                    # Unlike legacy routes, Designer must never fall back to
                    # the initial project's history when a scope is omitted.
                    if self.path == "/api/graph-designer" and not scopes:
                        raise PermissionError
                    if not self.server.projects.factory:
                        self.access = "read"
                    payload = self.server.projects.dispatch(
                        self.server.data.role,
                        scopes[0] if scopes else "",
                        self.path,
                        body,
                        lambda scoped: self._action(body, scoped),
                    )
                else:
                    payload = self._action(body)
            except PermissionError:
                if (
                    not self.server.projects
                    and not isinstance(self.server.data, ReleaseDesk)
                    and not scopes
                    and self.path
                    not in (
                        "/api/agent-fleet",
                        "/api/agent-harness",
                        "/api/graph-designer",
                        "/api/graph-lifecycle",
                        "/api/graph-runtime",
                    )
                ):
                    raise
                self._send(403, b"{}")
                return
            if not _browser_safe(payload):
                self._send(422, b"{}")
                return
            result = json.dumps(payload, allow_nan=False).encode()
        except DirectoryUnavailable:
            self._send(503, b"{}")
        except (Conflict, WorkspaceConflict):
            self._send(409, b"{}")
        except ValueError:
            self._send(400, b"{}")
        except DurableError as error:
            if isinstance(self.server.data, ReleaseDesk):
                if error.code == "FORBIDDEN":
                    self._send(403, b"{}")
                    return
                if error.code in (
                    "STALE_REVISION",
                    "INVALID_RELEASE",
                    "NO_LIVE_WORKER",
                    "POLICY_REVOKED",
                ):
                    self._send(409, b"{}")
                    return
            if self.path == "/api/lab-connect" and error.code == "FORBIDDEN":
                self._send(403, b"{}")
                return
            if (
                self.path in ("/api/lab-review", "/api/submissions")
                and error.code == "FORBIDDEN"
            ):
                self._send(403, b'{"reviewRefused":true}')
                return
            self._send(
                409 if error.code in ("POLICY_CONFLICT", "CHANGE_UNAVAILABLE") else 503,
                b"{}",
            )
        except Exception:
            self._send(503, b"{}")
        else:
            self._send(200, result)

    def _authorize(
        self, auth: str, body: dict[str, Any], *, preflight: bool = False
    ) -> bool:
        if not auth.startswith("Bearer "):
            return False
        token = auth[7:]
        identity = self.server.identity
        if identity is None:
            return self.path.startswith("/api/") and secrets.compare_digest(
                token.encode(), self.server.token.encode()
            )
        if self.path.startswith("/auth/") and body:
            return False
        if preflight:
            return identity.sessions.valid(token, touch=False)
        self.access = identity.authorize(
            token,
            touch=self.path == "/auth/activity",
            logout=self.path == "/auth/logout",
        )
        return bool(self.access)

    def _submissions_enabled(
        self, source: StudioData | Admin | Reader | ReleaseDesk
    ) -> bool:
        return (
            isinstance(source, StudioData)
            and self.server.identity is None
            and source.role in ("author", "reviewer")
            and callable(vars(source).get("lab_submissions"))
        )

    def _connect_enabled(
        self, source: StudioData | Admin | Reader | ReleaseDesk
    ) -> bool:
        return (
            isinstance(source, StudioData)
            and self.server.identity is None
            and source.role == "author"
            and source._distributed is not None
            and callable(vars(source).get("lab_connect_change"))
        )

    def _graph_enabled(self, source: StudioData | Admin | Reader | ReleaseDesk) -> bool:
        return (
            isinstance(source, StudioData)
            and self.server.identity is None
            and source.role in ("author", "reviewer")
            and callable(vars(source).get("lab_graph"))
        )

    def _lab_enabled(self, source: StudioData | Admin | Reader | ReleaseDesk) -> bool:
        return (
            isinstance(source, StudioData)
            and self.server.identity is None
            and source.role == "reviewer"
            and callable(vars(source).get("lab_review"))
        )

    def _action(self, body: dict[str, Any], scoped: StudioData | None = None) -> object:
        source = scoped if scoped is not None else self.server.data
        if isinstance(source, ReleaseDesk):
            if self.path == "/api/snapshot" and not body:
                return source.snapshot()
            if self.path == "/api/graph-runtime":
                return source.request(self.access, body)
            raise ValueError
        if isinstance(source, TravelReader):
            return source.action(self.path, body)
        if (
            isinstance(source, AgentReport)
            and self.path == "/api/budget"
            and source.writable
        ):
            return source.budget(body)
        if isinstance(source, Reader):
            if self.path != "/api/snapshot" or body:
                raise ValueError
            return source.snapshot()
        runtime = (
            vars(source).get("graph_runtime")
            if isinstance(source, StudioData) and not self.server.projects
            else None
        )
        production = isinstance(source, StudioData) and vars(source).get(
            "production_runtime"
        )
        if production and self.server.identity is None:
            raise PermissionError
        lifecycle = (
            vars(scoped).get("lab_graph_lifecycle")
            if scoped is not None
            and self.server.projects
            and self.server.projects.factory
            and self._graph_enabled(scoped)
            else None
        )
        if self.path == "/api/graph-lifecycle":
            if not callable(lifecycle) or scoped is None:
                raise PermissionError
            op = body.get("op")
            if op in ("propose", "submit") and scoped.role != "author":
                raise PermissionError
            if op in ("decide", "approve") and scoped.role != "reviewer":
                raise PermissionError
            scoped._changes().current()
            return lifecycle(scoped, body)
        if self.path == "/api/graph-runtime":
            if not callable(runtime):
                raise PermissionError
            access = self.access if self.server.identity is not None else source.role
            return runtime(source, access, body)
        if self.path == "/api/snapshot" and not body:
            result = source.snapshot()
            if self.access == "read":
                result["role"] = "reader"
            if self.server.control:
                result["control"] = True
            if isinstance(source, StudioData) and self._lab_enabled(source):
                result["labReview"] = True
            if callable(runtime):
                result["graphRuntime"] = True
                if production:
                    result["productionRuntime"] = True
            if callable(lifecycle):
                result["graphLifecycle"] = True
            if self._graph_enabled(source):
                result["labGraph"] = True
            if self._submissions_enabled(source):
                result["labSubmissions"] = True
                if (
                    scoped is not None
                    and self.server.projects
                    and self.server.projects.factory
                    and vars(scoped).get("lab_workflow_library")
                ):
                    result["workflowLibrary"] = True
            if self._connect_enabled(source):
                result["labConnect"] = True
            return result
        if isinstance(source, StudioData):
            if self.path == "/api/graph-designer":
                if not self._graph_enabled(source):
                    raise PermissionError
                source._changes().current()
                return vars(source)["lab_graph"](
                    source._tenant, source._workspace, source.role, body
                )
            if self.path in ("/api/agent-fleet", "/api/agent-harness"):
                source._changes().current()
                port = "lab_fleet" if self.path == "/api/agent-fleet" else "lab_harness"
                handler = vars(source).get(port)
                if self.server.identity is not None or not callable(handler):
                    if body:
                        raise PermissionError
                    return dict(
                        tenant=source._tenant,
                        workspace=source._workspace,
                        role=source.role,
                        available=False,
                    )
                return handler(source._tenant, source._workspace, source.role, body)
            if self.path == "/api/ecosystem":
                from tools._studio_catalog import catalog

                source._changes().current()
                role = "reader" if self.access == "read" else source.role
                lab = vars(source).get("lab_ecosystem")
                if self.server.identity is None and lab is not None:
                    return lab(source._tenant, source._workspace, role, body)
                return dict(
                    tenant=source._tenant,
                    workspace=source._workspace,
                    role=role,
                    lab=False,
                    components=catalog(role, self.server.control is not None, False),
                )
            if self.path == "/api/lab-connect":
                source._changes().current()
                return getattr(source, "lab_connect_change")(
                    source._tenant, source._workspace, body
                )
            if self.path == "/api/submissions":
                return getattr(source, "lab_submissions")(source, body)
            if self.path == "/api/incidents":
                from tools._studio_incidents import incidents

                return incidents(source, body)
            if self.path == "/api/trends":
                from time import time

                from tools._studio_trends import trends

                source._changes().current()
                if source._ledger is None:
                    return None
                return trends(source._ledger, source._tenant, int(time() * 1000), body)
            if self.path == "/api/investigate":
                return investigate(source, body)
            if self.path in (
                "/api/comparison",
                "/api/installed",
                "/api/campaign",
                "/api/extensions",
                "/api/distributed",
            ):
                if body:
                    raise ValueError
                return source.evidence(self.path.rsplit("/", 1)[1])
            if self.path == "/api/history":
                return history(source, body)
            if self.path == "/api/timeline":
                return timeline(source, body)
            if self.path == "/api/lab-review":
                return getattr(source, "lab_review")(body)
            if self.path in (
                "/api/sandbox",
                "/api/connect",
                "/api/mailbox",
                "/api/recovery",
            ):
                current = source._changes().current()
                if self.path == "/api/sandbox":
                    if body.get("op") == "prepare":
                        from tools._studio_review import prepare_review

                        return prepare_review(
                            body,
                            source._tenant,
                            vars(source).get("lab_review_workspace", source._workspace),
                            current[0],
                        )
                    from tools._studio_sandbox import sandbox

                    return sandbox(body)
                if self.path == "/api/mailbox":
                    return mailbox(body)
                if self.path == "/api/recovery":
                    return compare_manifests(source._workspace, body)
                if body:
                    raise ValueError
                from maple.connect import connector_inventory

                return {"operations": connector_inventory()}
        if self.path == "/api/control" and not isinstance(source, Admin):
            control = self.server.control
            if not control:
                raise ValueError
            if body:
                op = body.get("op")
                if not (
                    (
                        op
                        in (
                            "pool_request",
                            "pool_approve",
                            "pool_reject",
                            *_LIFE_ACTIONS,
                        )
                        and set(body) == {"op", "version"}
                        and type(body["version"]) is int
                        and 0 <= body["version"] < 2**53
                    )
                    or (op == "request" and set(body) == {"op"})
                    or (
                        op in ("approve", "reject", "requeue", "allow", "deny")
                        and set(body) == {"op", "id"}
                        and isinstance(body["id"], str)
                    )
                ):
                    raise ValueError
            if control.background:
                source._changes()
            else:
                control.collect(source.operations())
            if body:
                # Recheck managed authority after potentially slow reporting reads.
                if not self._authorize(self.headers["Authorization"], body):
                    raise ValueError
                control.decide(self.access, body)
                return {"recorded": True}
            return control.report(self.access)
        if (
            self.path == "/api/operations"
            and not body
            and not isinstance(source, Admin)
        ):
            return source.operations()
        if isinstance(source, Admin):
            if (
                self.path == "/api/directory"
                and set(body) == {"version", "command"}
                and isinstance(body["command"], dict)
            ):
                target = source.directory.change(
                    source.actor, body["version"], body["command"]
                )
                return {"id": target}
            raise ValueError
        if (
            self.path == "/api/propose"
            and set(body) == {"draft"}
            and isinstance(body["draft"], dict)
        ):
            return {"change": source.propose(body["draft"])}
        if isinstance(body.get("change"), str):
            if self.path == "/api/inspect" and set(body) == {"change"}:
                return source.inspect(body["change"])
            if (
                self.path == "/api/decide"
                and set(body) == {"change", "approve", "confirmation"}
                and type(body["approve"]) is bool
                and isinstance(body["confirmation"], str)
            ):
                source.decide(
                    body["change"],
                    approve=body["approve"],
                    confirmation=body["confirmation"],
                )
                return {"recorded": True}
        raise ValueError


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tenant", required=True)
    parser.add_argument("--workspace", required=True)
    parser.add_argument(
        "--role", choices=("author", "reviewer", "operator", "approver"), required=True
    )
    parser.add_argument(
        "--observe-ledger",
        type=Path,
        help="Existing private Observe ledger dedicated to this workspace",
    )
    parser.add_argument(
        "--observe-workspace", help="Confirm the workspace of the dedicated ledger"
    )
    stores = parser.add_mutually_exclusive_group()
    stores.add_argument("--directory", type=Path)
    stores.add_argument("--shared-directory", type=Path)
    stores.add_argument("--native-directory", type=Path)
    methods = parser.add_mutually_exclusive_group()
    methods.add_argument("--identity", type=Path)
    methods.add_argument("--enroll-local", type=Path)
    parser.add_argument(
        "--production-manifest",
        type=Path,
        help="Bind registered production workflows to a managed identity",
    )
    parser.add_argument(
        "--control-journal", type=Path, help="Private local fleet journal"
    )
    parser.add_argument("--cluster", help="Local reporting cluster")
    parser.add_argument(
        "--control-rules", help="JSON map of cluster names to thresholds"
    )
    parser.add_argument(
        "--scheduler",
        action="store_true",
        help="Enable managed admission for one configured private scheduler",
    )
    parser.add_argument(
        "--lifecycle",
        action="store_true",
        help="Manage one resident agent pool in the configured scheduler database",
    )
    delivery_args(parser, required=False)
    parser.add_argument(
        "--background-reports",
        action="store_true",
        help="Use independent fleet collection",
    )
    parser.add_argument("--username")
    args = parser.parse_args()
    release = args.role in ("operator", "approver")
    if release and (
        args.directory
        or args.shared_directory
        or args.native_directory
        or args.observe_ledger
        or not (args.enroll_local or (args.identity and args.production_manifest))
    ):
        parser.error(
            "Use --identity and --production-manifest or enroll a release account"
        )
    if args.production_manifest and not (
        args.identity and (release or os.getenv("MAPLE_PRODUCTION_PG_USER"))
    ):
        parser.error("Production requires --identity and MAPLE_PRODUCTION_PG_USER")
    fleet = (args.control_journal, args.cluster, args.control_rules)
    if any(value is not None for value in fleet) and not (
        all(fleet)
        and args.identity
        and (args.directory or args.shared_directory or args.native_directory)
    ):
        parser.error(
            "Control Center requires a managed identity, journal, cluster and rules"
        )
    if (args.scheduler or args.lifecycle) and not (
        all(fleet) and args.native_directory
    ):
        parser.error("Scheduler requires a native directory and managed Control Center")
    delivery = (args.delivery_queue, args.receiver_port, args.receiver_ca)
    if (args.background_reports and not all(fleet)) or (
        any(v is not None for v in delivery) and not (all(delivery) and all(fleet))
    ):
        parser.error("Use managed fleet settings and complete delivery configuration")
    if (args.observe_ledger is None) != (args.observe_workspace is None) or (
        args.observe_ledger
        and (
            args.observe_workspace != args.workspace
            or not args.observe_ledger.is_file()
            or args.enroll_local
        )
    ):
        parser.error(
            "Use an existing ledger with a matching --observe-workspace when serving"
        )
    if (args.username is None) != (args.enroll_local is None):
        parser.error("--username and --enroll-local must be used together")
    if (
        args.directory or args.shared_directory or args.native_directory
    ) and not args.identity:
        parser.error("--directory requires a managed --identity profile")
    if args.enroll_local:
        try:
            enroll(
                args.enroll_local,
                args.username,
                args.tenant,
                args.workspace,
                os.environ["MAPLE_PG_USER"],
                args.role,
            )
        except (KeyError, ValueError, OSError, EOFError):
            parser.error(
                "Enrollment failed. Check terminal, operator, path and factors."
            )
        print("Enrolled. Sign in with the next authenticator code.")
        return
    if release:
        from tools._production_manifest import load

        try:
            bundle = load(args.production_manifest)
            if (args.tenant, args.workspace) != (bundle.tenant, bundle.workspace):
                raise ValueError
            desk = ReleaseDesk(Database.from_env(), bundle, args.role)
            profile = load_identity(args.identity, desk)
        except (ValueError, DurableError, OSError):
            parser.error(
                "Check the release identity, manifest, project and database grants"
            )
        with StudioServer(desk, identity=profile) as listener:
            print(listener.origin, profile.mode, flush=True)
            try:
                listener.serve_forever()
            except KeyboardInterrupt:
                pass
        return
    try:
        db = Database.from_env()
        reader = replace(
            db,
            user=os.environ["MAPLE_REPORT_USER"],
            password=os.getenv("MAPLE_REPORT_PASSWORD"),
        )
        runtime = runtime_database()
        data = StudioData(
            ledger=(
                Ledger(args.observe_ledger, args.tenant)
                if args.observe_ledger
                else None
            ),
            operator=db,
            reporting=reader,
            runtime=runtime,
            tenant=args.tenant,
            workspace=args.workspace,
            role=args.role,
        )
        directory = Directory(args.directory, args.tenant) if args.directory else None
        if args.shared_directory:
            from tools._studio_shared import SharedDirectory

            directory = SharedDirectory(args.shared_directory, args.tenant)
        if args.native_directory:
            from tools._studio_custody import Custody

            directory = Custody(args.native_directory, args.tenant)
        identity = (
            load_identity(args.identity, data, directory=directory)
            if args.identity
            else None
        )
        if args.production_manifest:
            from tools._production_manifest import load
            from tools._studio_graph_runtime import attach_production

            login = replace(
                runtime,
                user=os.environ["MAPLE_PRODUCTION_PG_USER"],
                password=os.getenv("MAPLE_PRODUCTION_PG_PASSWORD"),
            )
            attach_production(data, login, load(args.production_manifest))
        data.snapshot()
        control = (
            Control(*fleet, identity) if identity and args.control_journal else None
        )
        if control:
            if args.scheduler or args.lifecycle:
                scheduler_db = Database(
                    os.environ["MAPLE_SCHEDULER_USER"],
                    os.environ["MAPLE_SCHEDULER_DATABASE"],
                    unix_sock=os.getenv("MAPLE_SCHEDULER_SOCKET"),
                    host=os.getenv("MAPLE_SCHEDULER_HOST"),
                    port=int(os.getenv("MAPLE_SCHEDULER_PORT", "5432")),
                    ca=os.getenv("MAPLE_SCHEDULER_CA"),
                    password=os.getenv("MAPLE_SCHEDULER_PASSWORD"),
                )
                if args.scheduler:
                    control.scheduler = PgLedger(
                        scheduler_db, args.tenant, args.workspace
                    )
                    control.scheduler.report()
                if args.lifecycle:
                    control.lifecycle = Life(scheduler_db, args.tenant, args.workspace)
                    control.lifecycle.report()
            control.background = args.background_reports
            if args.delivery_queue:
                receiver = Receiver(
                    args.receiver_port, args.receiver_ca, args.receiver_format
                )
                control.queue = receiver.queue(args.delivery_queue, control._store)
    except (KeyError, ValueError, DurableError, OSError):
        parser.error("Check identity file, scope, reader connections and privileges.")
    with StudioServer(data, identity=identity, control=control) as host:
        if identity:
            print(host.origin, identity.mode, flush=True)
        else:
            print(host.origin, "Session key", host.token, flush=True)
        try:
            host.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
